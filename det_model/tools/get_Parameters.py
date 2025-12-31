# Copyright (c) OpenMMLab. All rights reserved.
import argparse
import sys 
sys.path.append('/mnt/d/L/Fork/Rope_mm3d')
import torch
from mmengine import Config, DictAction
from mmengine.registry import init_default_scope

from mmdet3d.registry import MODELS

try:
    from mmcv.cnn import get_model_complexity_info
except ImportError:
    raise ImportError('Please upgrade mmcv to >0.6.2')


def parse_args():
    parser = argparse.ArgumentParser(description='Train a detector')
    parser.add_argument('--config', default='configs/rope/parta2_rope_model.py', help='train config file path')
    parser.add_argument(
        '--shape',
        type=int,
        nargs='+',
        default=[2560, 32, 3],
        help='input point cloud size')
    parser.add_argument(
        '--modality',
        type=str,
        default='point',
        choices=['point', 'image', 'multi'],
        help='input data modality')
    parser.add_argument(
        '--cfg-options',
        nargs='+',
        action=DictAction,
        help='override some settings in the used config, the key-value pair '
        'in xxx=yyy format will be merged into config file. If the value to '
        'be overwritten is a list, it should be like key="[a,b]" or key=a,b '
        'It also allows nested list/tuple values, e.g. key="[(a,b),(c,d)]" '
        'Note that the quotation marks are necessary and that no white space '
        'is allowed.')
    args = parser.parse_args()
    return args

## 复杂输入
def my_input_constructor(input_shape, device):
    num_voxels = input_shape[0]  # 体素数，例如2000
    max_points_per_voxel = input_shape[1]  # 每个体素的最大点数，例如32
    feature_dim = input_shape[2]  # 每个点的特征维度，例如4

    voxels = torch.randn(num_voxels, max_points_per_voxel, feature_dim, device=device)
    num_points = torch.randint(0, max_points_per_voxel + 1, (num_voxels,), device=device)
    coors = torch.randint(0, 96, (num_voxels, 4), device=device)  

    # 创建 points 数据（假设与 voxels 的数据结构一致）
    # points = [torch.randn(90000, 3)]  # 
    # inputs =  {'points': points, 'voxels': {'voxels': voxels, 'num_points': num_points, 'coors': coors}}
    inputs =  {'voxels': {'voxels': voxels, 'num_points': num_points, 'coors': coors}}
    return {'inputs': inputs}

def main():
    args = parse_args()

    if args.modality == 'point':
        # assert len(args.shape) == 2, 'invalid input shape'
        input_shape = tuple(args.shape)
    elif args.modality == 'image':
        if len(args.shape) == 1:
            input_shape = (3, args.shape[0], args.shape[0])
        elif len(args.shape) == 2:
            input_shape = (3, ) + tuple(args.shape)
        else:
            raise ValueError('invalid input shape')
    elif args.modality == 'multi':
        raise NotImplementedError(
            'FLOPs counter is currently not supported for models with '
            'multi-modality input')

    cfg = Config.fromfile(args.config)
    if args.cfg_options is not None:
        cfg.merge_from_dict(args.cfg_options)
    init_default_scope(cfg.get('default_scope', 'mmdet3d'))

    model = MODELS.build(cfg.model)
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    model.to(device)  # 确保模型在指定的设备上
    model.eval()
    # 使用 lambda 包装 my_input_constructor 以传递 device 参数
    input_constructor = lambda input_shape: my_input_constructor(input_shape, device=device)
    
    flops, params = get_model_complexity_info(model, input_shape, input_constructor=input_constructor)
    # flops, params = get_model_complexity_info(model, input_shape)
    split_line = '=' * 30
    print(f'{split_line}\nInput shape: {input_shape}\n'
          f'Flops: {flops}\nParams: {params}\n{split_line}')
    print('!!!Please be cautious if you use the results in papers. '
          'You may need to check if all ops are supported and verify that the '
          'flops computation is correct.')


if __name__ == '__main__':
    main()
