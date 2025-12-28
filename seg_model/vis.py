import numpy as np
import open3d as o3d
'''
可视化Pointcept分割的结果
'''
def label_to_colors(labels, colormap=None):
    """将标签转换为对应的RGB颜色"""
    if colormap is None:
        # 定义默认颜色映射（可根据你的类别数扩展）
        colormap = np.array([
            # [255, 0, 0],  # 红色 - 类别0
            [150, 150, 150],
            [0, 255, 0],  # 绿色 - 类别1
            [0, 0, 255],  # 蓝色 - 类别2
            [255, 0, 0],  # 红色 - 类别3
            # [255, 255, 0],  # 黄色 - 类别3
            [255, 0, 255],  # 品红 - 类别4
            [0, 255, 255],  # 青色 - 类别5
            [128, 0, 0],  # 深红 - 类别6
            [0, 128, 0],  # 深绿 - 类别7
            [0, 0, 128],  # 深蓝 - 类别8
            [128, 128, 0],  # 橄榄色 - 类别9
            [128, 0, 128],  # 紫色 - 类别10
            [0, 128, 128],  # 蓝绿色 - 类别11
            [192, 192, 192]  # 银色 - 其他类别
        ])
    return colormap[labels]

def visualize_point_cloud(coords, labels, title):
    # 创建点云
    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(coords)
    colors = label_to_colors(labels.flatten())
    pcd.colors = o3d.utility.Vector3dVector(colors / 255.0)

    # 创建可视化窗口
    vis = o3d.visualization.Visualizer()
    vis.create_window(window_name=title, width=800, height=600)

    # 添加几何体
    vis.add_geometry(pcd)

    # 设置渲染选项
    render_opt = vis.get_render_option()
    render_opt.point_size = 3.0
    # render_opt.background_color = [0, 0, 0]  # 黑色背景
    render_opt.background_color = [256, 256, 256]   # 白色背景

    # 设置视角
    view_ctl = vis.get_view_control()
    view_ctl.set_front([0, 0, -1])  # 调整视角方向
    view_ctl.set_up([0, 1, 0])  # 设置垂直方向

    # 运行可视化
    vis.run()
    vis.destroy_window()

def visualize_comparison(coord_path, gt_label_path, pred_label_path):
    # 加载数据
    coords = np.load(coord_path)  # 点云坐标 (N,3)
    gt_labels = np.load(gt_label_path)  # GT标签 (N,)
    pred_labels = np.load(pred_label_path)  # 预测标签 (N,)

    # 单独展示GT点云
    visualize_point_cloud(coords, gt_labels, "Ground Truth Segmentation")

    # 单独展示预测点云
    visualize_point_cloud(coords, pred_labels, "Prediction Segmentation")

if __name__ == "__main__":
    # 示例路径 - 请根据实际路径修改
    scene_id = "break_331_3"  # 示例场景ID
    coord_path = f"../data/paper4_data/aug_s3dis_with-new-FPFH-33-v0.02/Area_3/{scene_id}/coord.npy"
    gt_label_path = f"../data/paper4_data/aug_s3dis_with-new-FPFH-33-v0.02/Area_3/{scene_id}/segment.npy"
    # pred_label_path = f"exp/s3dis/new/minkunet-evalepoch100_bs16_lr0.05_newaugdata/result/Area_3-qiao_169_1_pred.npy"
    # pred_label_path = f"exp/s3dis/new/spunet-evalepoch100_bs16_lr0.05_newaugdata/result/Area_3-qiao_169_1_pred.npy"  # 预测结果路径
    pred_label_path = f"../paper4_exp/Dual-2-7-v0.02_bs16_lr0.0003/result/Area_3-break_331_3_pred.npy"
    # pred_label_path = f"../paper4_exp/TransEdge-noFPFH-1_bs16_lr0.0003/result/Area_3-break_660_2_pred.npy"

    visualize_comparison(coord_path, gt_label_path, pred_label_path)