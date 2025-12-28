# 只增加了支持拼接 FPFH 特征后的点云数据（shape: N x (6+K)）的处理能力
# 保留原有逻辑，自动兼容 RGB 或 RGB+FPFH 格式的数据。

import os
import argparse
import glob
import numpy as np
from tqdm import tqdm
try:
    import open3d
except ImportError:
    import warnings
    warnings.warn("Please install open3d for parsing normal")

try:
    import trimesh
except ImportError:
    import warnings
    warnings.warn("Please install trimesh for parsing normal")

from concurrent.futures import ProcessPoolExecutor
from itertools import repeat

area_mesh_dict = {}


def parse_room(
    rooms_split, angle, dataset_root, output_root, align_angle=False, parse_normal=False
):
    classes = ["normal", "break", "wear", "qiao"]
    class2label = {cls: i for i, cls in enumerate(classes)}

    for room in tqdm(rooms_split, total=len(rooms_split)):
        print("Parsing: {}".format(room))
        source_dir = os.path.join(dataset_root, room)
        save_path = os.path.join(output_root, room)
        os.makedirs(save_path, exist_ok=True)
        object_path_list = sorted(glob.glob(os.path.join(source_dir, "Annotations/*.txt")))

        room_coords = []
        room_colors = []
        room_extras = []  # 兼容拼接的 FPFH
        room_normals = []
        room_semantic_gt = []
        room_instance_gt = []

        for object_id, object_path in enumerate(object_path_list):
            object_name = os.path.basename(object_path).split("_")[0]
            obj = np.loadtxt(object_path)
            coords = obj[:, :3]
            rgb = obj[:, 3:6]
            extra_feats = obj[:, 6:] if obj.shape[1] > 6 else None

            # 类别标签
            class_name = object_name if object_name in classes else "clutter"
            semantic_gt = np.repeat(class2label[class_name], coords.shape[0]).reshape([-1, 1])
            instance_gt = np.repeat(object_id, coords.shape[0]).reshape([-1, 1])

            # 记录数据
            room_coords.append(coords)
            room_colors.append(rgb)
            room_semantic_gt.append(semantic_gt)
            room_instance_gt.append(instance_gt)
            if extra_feats is not None:
                room_extras.append(extra_feats)

        room_coords = np.ascontiguousarray(np.vstack(room_coords))

        if parse_normal:
            x_min, z_max, y_min = np.min(room_coords, axis=0)
            x_max, z_min, y_max = np.max(room_coords, axis=0)
            z_max = -z_max
            z_min = -z_min
            max_bound = np.array([x_max, y_max, z_max]) + 0.1
            min_bound = np.array([x_min, y_min, z_min]) - 0.1
            bbox = open3d.geometry.AxisAlignedBoundingBox(min_bound=min_bound, max_bound=max_bound)
            room_mesh = (
                area_mesh_dict[os.path.dirname(room)]
                .crop(bbox)
                .transform(np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]]))
            )
            vertices = np.array(room_mesh.vertices)
            faces = np.array(room_mesh.triangles)
            vertex_normals = np.array(room_mesh.vertex_normals)
            room_mesh = trimesh.Trimesh(vertices=vertices, faces=faces, vertex_normals=vertex_normals)
            (closest_points, distances, face_id) = room_mesh.nearest.on_surface(room_coords)
            room_normals = room_mesh.face_normals[face_id]

        if align_angle:
            angle = (2 - angle / 180) * np.pi
            rot_cos, rot_sin = np.cos(angle), np.sin(angle)
            rot_t = np.array([[rot_cos, -rot_sin, 0], [rot_sin, rot_cos, 0], [0, 0, 1]])
            room_center = (np.max(room_coords, axis=0) + np.min(room_coords, axis=0)) / 2
            room_coords = (room_coords - room_center) @ np.transpose(rot_t) + room_center
            if parse_normal:
                room_normals = room_normals @ np.transpose(rot_t)

        # 保存 numpy 文件
        np.save(os.path.join(save_path, "coord.npy"), room_coords.astype(np.float32))
        np.save(os.path.join(save_path, "color.npy"), np.vstack(room_colors).astype(np.uint8))
        np.save(os.path.join(save_path, "segment.npy"), np.vstack(room_semantic_gt).astype(np.int16))
        np.save(os.path.join(save_path, "instance.npy"), np.vstack(room_instance_gt).astype(np.int16))

        if room_extras:
            np.save(os.path.join(save_path, "fpfh.npy"), np.vstack(room_extras).astype(np.float32))

        if parse_normal:
            np.save(os.path.join(save_path, "normal.npy"), room_normals.astype(np.float32))


def main_process():
    parser = argparse.ArgumentParser()
    parser.add_argument("--splits", default=["Area_1", "Area_2", "Area_3"], nargs="+",
                        choices=["Area_1", "Area_2", "Area_3", "Area_4", "Area_5", "Area_6"])
    parser.add_argument("--dataset_root", default="/mnt/d/L/Fork/data/paper4_data/aug_Stanford3dDataset_v1.2_Aligned_Version_withFPFH_1-v_size-0.05")
    parser.add_argument("--output_root", default="/mnt/d/L/Fork/data/paper4_data/aug_s3dis_withFPFH_1-v_size-0.05")
    parser.add_argument("--raw_root", default=None)
    parser.add_argument("--align_angle", action="store_true")
    parser.add_argument("--parse_normal", action="store_true")
    parser.add_argument("--num_workers", default=1, type=int)
    args = parser.parse_args()

    if args.parse_normal:
        assert args.raw_root is not None

    room_list = []
    for split in args.splits:
        split_path = os.path.join(args.dataset_root, split)
        subdirs = [d.name for d in os.scandir(split_path) if d.is_dir()]
        room_list.extend([f"{split}/{subdir}" for subdir in subdirs])

    if args.parse_normal:
        print("Loading raw mesh file ...")
        for split in args.splits:
            if split != "Area_5":
                mesh_dir = os.path.join(args.raw_root, split, "3d", "rgb.obj")
                mesh = open3d.io.read_triangle_mesh(mesh_dir)
                mesh.triangle_uvs.clear()
            else:
                mesh_a_dir = os.path.join(args.raw_root, f"{split}a", "3d", "rgb.obj")
                mesh_b_dir = os.path.join(args.raw_root, f"{split}b", "3d", "rgb.obj")
                mesh_a = open3d.io.read_triangle_mesh(mesh_a_dir)
                mesh_b = open3d.io.read_triangle_mesh(mesh_b_dir)
                mesh_a.triangle_uvs.clear()
                mesh_b.triangle_uvs.clear()
                mesh_b = mesh_b.transform(np.array([[0, 0, -1, -4.097], [0, 1, 0, 0], [1, 0, 0, -6.226], [0, 0, 0, 1]]))
                mesh = mesh_a + mesh_b
            area_mesh_dict[split] = mesh
            print(f"{split} mesh loaded")

    print("Processing scenes...")
    angle = ()
    parse_room(room_list, angle, args.dataset_root, args.output_root,
               align_angle=args.align_angle, parse_normal=args.parse_normal)


if __name__ == "__main__":
    main_process()
