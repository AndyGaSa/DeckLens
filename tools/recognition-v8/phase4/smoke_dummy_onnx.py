"""Mechanics smoke only: no examples, no fitting, temp artifact removed on exit."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from count_models import mobile_net, mobile_onnx


def main():
    torch,net=mobile_net()
    import torchvision
    import onnx
    with TemporaryDirectory(prefix="v8_UNTRAINED_onnx_") as tmp:
        path=Path(tmp)/"UNTRAINED_DUMMY_DELETE.onnx"
        error=mobile_onnx(torch,net,path)
        size=path.stat().st_size
    print(json.dumps(dict(scope="untrained zero-tensor ONNX plumbing only; not accuracy or model",
                          torch=torch.__version__,torchvision=torchvision.__version__,onnx=onnx.__version__,
                          max_cpu_abs_difference=error,temporary_bytes=size,artifact_deleted=not path.exists()),indent=2))


if __name__=="__main__":main()
