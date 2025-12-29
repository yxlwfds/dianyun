import open3d as o3d
import numpy as np
import os
from tqdm import tqdm

# 类别字典仅用于计算 Fisher Score
CATEGORY_MAP = {
    'normal': 0,
    'break': 1,
    'wear': 2,
    'qiao': 3
}

def load_txt_points_with_rgb(file_path):
    data = np.loadtxt(file_path)  # shape (N, 6)
    xyz = data[:, :3]
    rgb = data[:, 3:]
    return xyz, rgb

def compute_fpfh(xyz, voxel_size=0.01):
    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(xyz)
    pcd.estimate_normals(o3d.geometry.KDTreeSearchParamHybrid(radius=voxel_size*2, max_nn=30))
    fpfh = o3d.pipelines.registration.compute_fpfh_feature(
        pcd,
        o3d.geometry.KDTreeSearchParamHybrid(radius=voxel_size*5, max_nn=100)
    )
    return np.asarray(fpfh.data).T  # (N, 33)

def compute_fisher_score(fpfh_all, labels_all, num_classes=4):
    D = fpfh_all.shape[1]
    scores = np.zeros(D)
    for i in range(D):
        fi = fpfh_all[:, i]
        total_mean = np.mean(fi)
        numerator = 0.0
        denominator = 0.0
        for c in range(num_classes):
            idx = (labels_all == c)
            if np.sum(idx) == 0:
                continue
            mu_c = np.mean(fi[idx])
            sigma_c = np.std(fi[idx])
            numerator += (mu_c - total_mean) ** 2
            denominator += sigma_c ** 2
        scores[i] = numerator / (denominator + 1e-8)
    return scores

def scan_and_process_dataset(dataset_root, voxel_size=0.01, top_k=5):
    fpfh_list = []
    label_list = []

    print("提取用于 Fisher Score 的样本中...")

    for area in os.listdir(dataset_root):
        area_path = os.path.join(dataset_root, area)
        if not os.path.isdir(area_path): continue

        for scene in os.listdir(area_path):
            scene_path = os.path.join(area_path, scene)
            ann_dir = os.path.join(scene_path, 'Annotations')
            if not os.path.exists(ann_dir): continue

            for txt_file in os.listdir(ann_dir):
                for cat_name in CATEGORY_MAP:
                    if cat_name in txt_file.lower():
                        file_path = os.path.join(ann_dir, txt_file)
                        xyz, _ = load_txt_points_with_rgb(file_path)
                        if xyz.shape[0] < 10:
                            continue
                        try:
                            fpfh = compute_fpfh(xyz, voxel_size)
                            fpfh_list.append(fpfh)
                            label_list.append(np.full((fpfh.shape[0],), CATEGORY_MAP[cat_name]))
                        except:
                            print(f"[FPFH FAIL] {file_path}")
                        break

    fpfh_all = np.concatenate(fpfh_list, axis=0)
    labels_all = np.concatenate(label_list, axis=0)

    print(f"\n共收集 {fpfh_all.shape[0]} 个点用于计算 Fisher Score...")

    fisher_scores = compute_fisher_score(fpfh_all, labels_all, num_classes=4)
    topk_idx = np.argsort(fisher_scores)[::-1][:top_k]

    print(f"\nTop-{top_k} FPFH 特征维度（0-based）: {topk_idx.tolist()}")
    print(f"对应分数: {fisher_scores[topk_idx]}")

    return topk_idx

def apply_fpfh_to_all_txt_files(dataset_root, save_root, selected_dims, voxel_size=0.01):
    os.makedirs(save_root, exist_ok=True)

    print("\n开始处理所有 .txt 点云文件并保存增强版本...")

    for area in tqdm(os.listdir(dataset_root), desc="Areas"):
        area_path = os.path.join(dataset_root, area)
        if not os.path.isdir(area_path): continue

        for subfolder in os.listdir(area_path):
            subfolder_path = os.path.join(area_path, subfolder)
            if not os.path.isdir(subfolder_path): continue

            for root, dirs, files in os.walk(subfolder_path):
                for txt_file in files:
                    if not txt_file.endswith('.txt'): continue

                    file_path = os.path.join(root, txt_file)
                    try:
                        xyz, rgb = load_txt_points_with_rgb(file_path)
                        if xyz.shape[0] < 10:
                            print(f"[SKIP] 少于 10 个点: {file_path}")
                            continue

                        fpfh = compute_fpfh(xyz, voxel_size)
                        fpfh_selected = fpfh[:, selected_dims]
                        features = np.concatenate([xyz, rgb, fpfh_selected], axis=1)

                        # 构建镜像保存路径
                        relative_path = os.path.relpath(file_path, dataset_root)
                        save_path = os.path.join(save_root, relative_path)
                        os.makedirs(os.path.dirname(save_path), exist_ok=True)

                        # 保存为 txt 文件
                        np.savetxt(save_path, features, fmt='%.6f')
                    except Exception as e:
                        print(f"[ERROR] FPFH失败或保存失败: {file_path} | {e}")
                        continue

    print("\n✅ 所有点云已处理并增强保存完毕。")

def main():
    dataset_root = '/mnt/d/L/Fork/data/paper4_data/aug_Stanford3dDataset_v1.2_Aligned_Version'
    save_root = '/mnt/d/L/Fork/data/paper4_data/aug_Stanford3dDataset_v1.2_Aligned_Version_withFPFH_1-v_size-0.05'
    top_k = 1
    voxel_size = 0.05

    # 第一步：扫描部分数据计算 Fisher Score，选出最有效的 FPFH 维度
    top_k_dims = scan_and_process_dataset(dataset_root, voxel_size=voxel_size, top_k=top_k)

    # 第二步：增强所有 txt 点云，保存为增强后的 txt（保持原结构）
    apply_fpfh_to_all_txt_files(
        dataset_root=dataset_root,
        save_root=save_root,
        selected_dims=top_k_dims,
        voxel_size=voxel_size
    )

if __name__ == "__main__":
    main()
