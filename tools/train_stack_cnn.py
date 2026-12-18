import argparse
import random
from pathlib import Path

import cv2 as cv
import numpy as np
import torch
from torch import nn

from stack_cnn import crop, tensor

U = random.uniform
R = random.randint


def network():
    layers = []
    prev = 3
    for c, stride in [
        (12, 2),
        (16, 1),
        (24, 2),
        (24, 1),
        (32, 2),
        (32, 1),
        (40, (2, 1)),
    ]:
        layers.extend(
            [
                nn.Conv2d(prev, c, 3, stride=stride, padding=1, bias=False),
                nn.BatchNorm2d(c),
                nn.ReLU(),
            ]
        )
        prev = c
    return nn.Sequential(
        *layers,
        nn.AvgPool2d((4, 1)),
        nn.Flatten(),
        nn.Dropout(0.18),
        nn.Linear(40 * 8, 4),
    )


def synth(art):
    n = R(1, 4)
    f = random.choice(art)
    tile = np.zeros((64, 64, 3), np.uint8)
    tile[:] = np.random.randint(10, 160, (3,))
    step = U(9, 15)
    left = 49 - step * (n - 1)
    sleeve = R(15, 236)
    drift = U(-2, 2)

    def paste(img, x, y, shear):
        g = cv.copyMakeBorder(
            img, 1, 1, 1, 1, cv.BORDER_CONSTANT, value=(sleeve, sleeve, sleeve)
        )
        mat = np.float32([[1, shear / 64, x - shear / 2 - 1], [0, 1, y - 1]])
        cv.warpAffine(g, mat, (64, 64), dst=tile, borderMode=cv.BORDER_TRANSPARENT)

    if random.random() > 0.13:
        paste(random.choice(art), left - 50 - U(2, 15), U(-6, 8), U(-5, 5))
    for i in reversed(range(n)):
        paste(f, 48 - step * i + U(-1.6, 1.6), 4 + U(-2, 2) + i * drift, U(-3, 3))
    return tile, n


def augment(tile):
    shear = U(-4, 4)
    zoom = U(0.93, 1.08)
    m = np.float32(
        [
            [zoom, shear / 64, 48 * (1 - zoom) + U(-2, 2) - shear / 2],
            [U(-0.042, 0.042), 1, U(-3, 3)],
        ]
    )
    a = cv.warpAffine(tile, m, (64, 64), borderMode=cv.BORDER_REFLECT)
    if random.random() < 0.67:
        a = cv.GaussianBlur(a, (5, 5), U(0.3, 1.1))
    if random.random() < 0.45:
        x = R(-18, 77)
        y = R(-20, 80)
        cv.ellipse(
            a, (x, y), (R(9, 28), R(8, 48)), R(0, 179), 0, 360, (R(160, 255),) * 3, -1
        )
    return a


def fit(x, y, folder):
    train = np.arange(len(y))
    net = network()

    paths = random.sample(sorted(folder.glob("*.jpg")), 700)
    art = [
        cv.resize(cv.imread(str(p)), (52, 56), interpolation=cv.INTER_AREA)
        for p in paths
    ]
    synthetic = [synth(art) for _ in range(6000)]
    sx = np.stack([a for a, n in synthetic])
    sy = np.int64([n - 1 for a, n in synthetic])
    optimizer = torch.optim.AdamW(net.parameters(), lr=0.004)
    epochs = 32
    lr = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, epochs)
    for epoch in range(epochs):

        size = 2048
        idx = np.random.choice(train, size, replace=True)
        ids = np.random.choice(len(sx), size if epoch < 22 else size // 4)
        pixels = np.concatenate([x[idx], sx[ids]])
        labels = np.concatenate([y[idx], sy[ids]])
        net.train()
        for batch in np.random.permutation(len(pixels)).reshape(-1, 64):
            inputs = torch.from_numpy(
                np.stack([tensor(augment(a)) for a in pixels[batch]])
            )
            optimizer.zero_grad()
            loss = nn.functional.cross_entropy(
                net(inputs), torch.from_numpy(labels[batch]), label_smoothing=0.025
            )
            loss.backward()
            optimizer.step()
        lr.step()
        print(epoch + 1, float(loss.detach()), flush=True)
    return net.eval()


def export(net, path):
    params = {}
    for j in range(7):
        conv, bn = net[3 * j], net[3 * j + 1]
        scale = bn.weight / torch.sqrt(bn.running_var + bn.eps)
        kernel = conv.weight * scale[:, None, None, None]
        params[f"w{j}"] = (
            kernel.detach()
            .numpy()
            .transpose(0, 2, 3, 1)
            .reshape(len(scale), -1)
            .astype("f2")
        )
        params[f"b{j}"] = (bn.bias - bn.running_mean * scale).detach().numpy()
    params["w7"] = net[-1].weight.detach().numpy().astype("f2")
    params["b7"] = net[-1].bias.detach().numpy()
    np.savez_compressed(path, **params)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("samples", type=Path)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seed", type=int, default=77)
    args = parser.parse_args()
    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.set_num_threads(1)
    cv.setNumThreads(1)
    with np.load(args.samples, allow_pickle=False) as data:
        tiles = data["tiles"]
        steps = data["spacing"]
        qty = data["quantity"]
        if (
            tiles.shape != (len(qty), 355, 256, 3)
            or steps.shape != qty.shape
            or not np.isin(qty, [1, 2, 3, 4]).all()
        ):
            raise ValueError("Invalid training samples")
        x = np.stack([crop(a, b) for a, b in zip(tiles, steps)])
        y = qty.astype(np.int64) - 1
    export(fit(x, y, args.catalog), args.output)


if __name__ == "__main__":
    main()
