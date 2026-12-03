import argparse
import json
from pathlib import Path

import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import Dataset
from torchvision import datasets, transforms
from tqdm import tqdm

from mobilenetv2 import MobileNetV2


class ClassSubsetDataset(Dataset):
    def __init__(self, base_dataset: datasets.ImageFolder, selected_indices: list[int]):
        self.base_dataset = base_dataset
        self.selected_indices = sorted(selected_indices)
        self.original_to_new = {original_idx: new_idx for new_idx, original_idx in enumerate(self.selected_indices)}
        self.classes = [base_dataset.classes[idx] for idx in self.selected_indices]
        self.class_to_idx = {name: idx for idx, name in enumerate(self.classes)}
        self.samples = [
            (path, self.original_to_new[target])
            for path, target in base_dataset.samples
            if target in self.original_to_new
        ]
        self.targets = [target for _, target in self.samples]

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, index):
        path, target = self.samples[index]
        sample = self.base_dataset.loader(path)
        if self.base_dataset.transform is not None:
            sample = self.base_dataset.transform(sample)
        if self.base_dataset.target_transform is not None:
            target = self.base_dataset.target_transform(target)
        return sample, target


def parse_args():
    parser = argparse.ArgumentParser(description="Train MobileNetV2 on a merged classification dataset.")
    parser.add_argument("--data-path", default="data_set/merged_dataset", help="Dataset root containing train/ and val/.")
    parser.add_argument("--weights", default="mobilenet_v2.pth", help="Pretrained MobileNetV2 weights path.")
    parser.add_argument("--save-path", default="MobileNetV2_5cls_96.pth", help="Where to save the best model.")
    parser.add_argument("--class-json", default="class_indices_5cls.json", help="Where to save class index mapping.")
    parser.add_argument(
        "--class-indices",
        type=int,
        nargs="+",
        default=[0, 1, 3, 75, 76],
        help="Optional original ImageFolder class indices to keep, for example: --class-indices 0 1 3 75 76",
    )
    parser.add_argument("--input-size", type=int, default=96, help="Input image size.")
    parser.add_argument(
        "--resize-size",
        type=int,
        default=None,
        help="Validation resize size before center crop. Defaults to round(input_size / 0.875).",
    )
    parser.add_argument("--epochs", type=int, default=15, help="Training epochs.")
    parser.add_argument("--batch-size", type=int, default=32, help="Batch size.")
    parser.add_argument("--lr", type=float, default=1e-4, help="Learning rate.")
    return parser.parse_args()


def build_filtered_dataset(dataset: datasets.ImageFolder, selected_indices: list[int] | None):
    if not selected_indices:
        return dataset

    valid_indices = sorted(set(selected_indices))
    assert min(valid_indices) >= 0, "class indices must be >= 0"
    assert max(valid_indices) < len(dataset.classes), (
        f"class index out of range, dataset has {len(dataset.classes)} classes"
    )
    return ClassSubsetDataset(dataset, valid_indices)


def main():
    args = parse_args()
    device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    print(f"using {device} device.")
    resize_size = args.resize_size or int(round(args.input_size / 0.875))

    data_transform = {
        "train": transforms.Compose([
            transforms.RandomResizedCrop(args.input_size),
            transforms.RandomHorizontalFlip(),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ]),
        "val": transforms.Compose([
            transforms.Resize(resize_size),
            transforms.CenterCrop(args.input_size),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ]),
    }

    dataset_root = Path(args.data_path).resolve()
    train_dir = dataset_root / "train"
    val_dir = dataset_root / "val"
    assert train_dir.exists(), f"train path does not exist: {train_dir}"
    assert val_dir.exists(), f"val path does not exist: {val_dir}"

    train_dataset = datasets.ImageFolder(root=str(train_dir), transform=data_transform["train"])
    validate_dataset = datasets.ImageFolder(root=str(val_dir), transform=data_transform["val"])
    train_dataset = build_filtered_dataset(train_dataset, args.class_indices)
    validate_dataset = build_filtered_dataset(validate_dataset, args.class_indices)
    train_num = len(train_dataset)
    val_num = len(validate_dataset)
    num_classes = len(train_dataset.classes)
    assert num_classes == len(validate_dataset.classes), "train/val selected class count mismatch"

    cla_dict = {idx: name for name, idx in train_dataset.class_to_idx.items()}
    with open(args.class_json, "w", encoding="utf-8") as json_file:
        json.dump(cla_dict, json_file, indent=4, ensure_ascii=False)

    nw = min([torch.get_num_threads(), args.batch_size if args.batch_size > 1 else 0, 8])
    print(f"Using {nw} dataloader workers every process")

    train_loader = torch.utils.data.DataLoader(
        train_dataset, batch_size=args.batch_size, shuffle=True, num_workers=nw
    )
    validate_loader = torch.utils.data.DataLoader(
        validate_dataset, batch_size=args.batch_size, shuffle=False, num_workers=nw
    )

    print(f"using {train_num} images for training, {val_num} images for validation.")
    print(f"number of classes: {num_classes}")
    print(f"input size: {args.input_size}")
    print(f"validation resize size: {resize_size}")
    print(f"selected classes: {train_dataset.classes}")

    net = MobileNetV2(num_classes=num_classes)

    model_weight_path = Path(args.weights)
    assert model_weight_path.exists(), f"file does not exist: {model_weight_path}"
    pre_weights = torch.load(model_weight_path, map_location="cpu")
    pre_dict = {k: v for k, v in pre_weights.items() if k in net.state_dict() and net.state_dict()[k].numel() == v.numel()}
    net.load_state_dict(pre_dict, strict=False)

    for param in net.features.parameters():
        param.requires_grad = True

    net.to(device)

    loss_function = nn.CrossEntropyLoss()
    params = [p for p in net.parameters() if p.requires_grad]
    optimizer = optim.Adam(params, lr=args.lr)

    best_acc = 0.0
    save_path = Path(args.save_path)
    train_steps = len(train_loader)
    for epoch in range(args.epochs):
        net.train()
        running_loss = 0.0
        train_bar = tqdm(train_loader)
        for images, labels in train_bar:
            optimizer.zero_grad()
            logits = net(images.to(device))
            loss = loss_function(logits, labels.to(device))
            loss.backward()
            optimizer.step()

            running_loss += loss.item()
            train_bar.set_description(f"train epoch[{epoch + 1}/{args.epochs}] loss:{loss:.3f}")

        net.eval()
        acc = 0.0
        with torch.no_grad():
            val_bar = tqdm(validate_loader)
            for val_images, val_labels in val_bar:
                outputs = net(val_images.to(device))
                predict_y = torch.max(outputs, dim=1)[1]
                acc += torch.eq(predict_y, val_labels.to(device)).sum().item()
                val_bar.set_description(f"valid epoch[{epoch + 1}/{args.epochs}]")

        val_accurate = acc / val_num
        print(f"[epoch {epoch + 1}] train_loss: {running_loss / train_steps:.3f}  val_accuracy: {val_accurate:.3f}")

        if val_accurate > best_acc:
            best_acc = val_accurate
            torch.save(net.state_dict(), save_path)
            print(f"saved best model to: {save_path.resolve()}")

    print("Finished Training")


if __name__ == "__main__":
    main()
