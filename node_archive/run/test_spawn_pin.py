import torch, multiprocessing as mp
def child():
    import torch
    x = torch.zeros(1024, dtype=torch.int32, pin_memory=True)
    y = x.to("cuda:0"); torch.cuda.synchronize(); print("child pinned->cuda ok")
if __name__ == "__main__":
    print("parent cuda avail", torch.cuda.is_available())
    mp.set_start_method("spawn"); p = mp.Process(target=child); p.start(); p.join(); print("child exit", p.exitcode)
