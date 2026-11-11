import torch, multiprocessing as mp
def child():
    import torch
    from vllm.v1.utils import CpuGpuBuffer
    for shape in [(1024, 192), (4096, 2048), (1, 1)]:
        b = CpuGpuBuffer(*shape, dtype=torch.int32, device=torch.device("cuda:0"), pin_memory=True)
        torch.cuda.synchronize(); print("buffer ok", shape)
    x = torch.zeros(1024, 192, dtype=torch.int32, pin_memory=True); y = x.to("cuda:0"); torch.cuda.synchronize(); print("plain ok")
if __name__ == "__main__":
    mp.set_start_method("spawn"); p = mp.Process(target=child); p.start(); p.join(); print("child exit", p.exitcode)
