import torch
import time

def test_cuda():
    print("--- CUDA Environment Check ---")
    print(f"PyTorch version: {torch.__version__}")
    print(f"CUDA available: {torch.cuda.is_available()}")
    
    if torch.cuda.is_available():
        print(f"CUDA version: {torch.version.cuda}")
        print(f"GPU Device count: {torch.cuda.device_count()}")
        print(f"Current device: {torch.cuda.current_device()}")
        print(f"Device name: {torch.cuda.get_device_name(0)}")
        
        # Test basic tensor operation
        print("\n--- Speed Test: CPU vs GPU ---")
        size = (5000, 5000)
        
        # CPU
        start = time.time()
        x = torch.randn(size)
        y = torch.randn(size)
        z = torch.matmul(x, y)
        cpu_time = time.time() - start
        print(f"CPU time (matmul 5000x5000): {cpu_time:.4f}s")
        
        # GPU
        device = torch.device("cuda")
        x = torch.randn(size).to(device)
        y = torch.randn(size).to(device)
        # Warmup
        _ = torch.matmul(x, y)
        torch.cuda.synchronize()
        
        start = time.time()
        z = torch.matmul(x, y)
        torch.cuda.synchronize()
        gpu_time = time.time() - start
        print(f"GPU time (matmul 5000x5000): {gpu_time:.4f}s")
        print(f"Speedup: {cpu_time/gpu_time:.2f}x")
        
        # Test get_graph_feature style operation
        print("\n--- DGCNN-style operation test ---")
        B, C, N, K = 1, 3, 10000, 20
        x = torch.randn(B, C, N).to(device)
        
        from torch import nn
        import torch.nn.functional as F
        
        def knn(x, k):
            inner = -2*torch.matmul(x.transpose(2, 1), x)
            xx = torch.sum(x**2, dim=1, keepdim=True)
            pairwise_distance = -xx - inner - xx.transpose(2, 1)
            idx = pairwise_distance.topk(k=k, dim=-1)[1]
            return idx

        start = time.time()
        idx = knn(x, k=K)
        torch.cuda.synchronize()
        print(f"KNN time (10k points, k=20): {time.time() - start:.4f}s")
        
    else:
        print("CUDA is not available. Please check your drivers and torch installation.")

if __name__ == "__main__":
    test_cuda()
