import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image


IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".bmp", ".webp")
DEFAULT_MEAN = (0.485, 0.456, 0.406)
DEFAULT_STD = (0.229, 0.224, 0.225)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Build an ST Edge AI validation .npz file with x_test/y_test arrays."
    )
    parser.add_argument(
        "--data-root",
        default="data_set/merged_dataset/val",
        help="Validation dataset root in ImageFolder layout.",
    )
    parser.add_argument(
        "--class-json",
        default="class_indices_5cls.json",
        help="Class index mapping JSON used to filter and order classes.",
    )
    parser.add_argument(
        "--output",
        default="stedgeai_5cls_val_full.npz",
        help="Output .npz path.",
    )
    parser.add_argument(
        "--samples-per-class",
        type=int,
        default=0,
        help="How many images to include from each class. Use 0 to include all validation images.",
    )
    parser.add_argument("--input-size", type=int, default=96, help="Model input size.")
    parser.add_argument(
        "--resize-size",
        type=int,
        default=110,
        help="Resize shorter side before center crop.",
    )
    return parser.parse_args()


def load_selected_classes(class_json_path: Path) -> list[str]:
    assert class_json_path.exists(), f"class json does not exist: {class_json_path}"
    with open(class_json_path, "r", encoding="utf-8") as f:
        class_map = {int(k): v for k, v in json.load(f).items()}
    return [class_map[idx] for idx in sorted(class_map)]


def resize_preserve_aspect(image: Image.Image, resize_size: int) -> Image.Image:
    width, height = image.size
    if width < height:
        new_width = resize_size
        new_height = int(round(height * resize_size / width))
    else:
        new_height = resize_size
        new_width = int(round(width * resize_size / height))
    return image.resize((new_width, new_height), Image.Resampling.BILINEAR)


def center_crop(image: Image.Image, output_size: int) -> Image.Image:
    width, height = image.size
    left = max((width - output_size) // 2, 0)
    top = max((height - output_size) // 2, 0)
    return image.crop((left, top, left + output_size, top + output_size))


def preprocess_image(image_path: Path, resize_size: int, input_size: int) -> np.ndarray:
    image = Image.open(image_path).convert("RGB")
    image = resize_preserve_aspect(image, resize_size)
    image = center_crop(image, input_size)

    array = np.asarray(image, dtype=np.float32) / 255.0
    mean = np.asarray(DEFAULT_MEAN, dtype=np.float32)
    std = np.asarray(DEFAULT_STD, dtype=np.float32)
    array = (array - mean) / std
    array = np.transpose(array, (2, 0, 1))
    return array.astype(np.float32)


def list_images(class_dir: Path, samples_per_class: int) -> list[Path]:
    image_paths = [path for path in sorted(class_dir.iterdir()) if path.suffix.lower() in IMAGE_EXTENSIONS]
    assert image_paths, f"no images found under class dir: {class_dir}"
    if samples_per_class > 0:
        return image_paths[:samples_per_class]
    return image_paths


def build_arrays(data_root: Path, selected_classes: list[str], samples_per_class: int, resize_size: int, input_size: int):
    x_samples: list[np.ndarray] = []
    y_samples: list[np.ndarray] = []
    picked_paths: list[str] = []

    for class_index, class_name in enumerate(selected_classes):
        class_dir = data_root / class_name
        assert class_dir.exists(), f"class dir does not exist: {class_dir}"
        for image_path in list_images(class_dir, samples_per_class):
            x_samples.append(preprocess_image(image_path, resize_size=resize_size, input_size=input_size))
            one_hot = np.zeros(len(selected_classes), dtype=np.float32)
            one_hot[class_index] = 1.0
            y_samples.append(one_hot)
            picked_paths.append(str(image_path))

    x_test = np.stack(x_samples, axis=0).astype(np.float32)
    y_test = np.stack(y_samples, axis=0).astype(np.float32)
    return x_test, y_test, picked_paths


def save_manifest(output_path: Path, selected_classes: list[str], picked_paths: list[str]):
    manifest_path = output_path.with_suffix(".txt")
    lines = [
        f"num_classes: {len(selected_classes)}",
        f"num_samples: {len(picked_paths)}",
        "",
        "class_index_to_name:",
    ]
    lines.extend([f"{idx}\t{name}" for idx, name in enumerate(selected_classes)])
    lines.extend([
        "",
        "sample_paths:",
    ])
    lines.extend(picked_paths)
    manifest_path.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")
    return manifest_path


def main():
    args = parse_args()
    data_root = Path(args.data_root).resolve()
    class_json_path = Path(args.class_json).resolve()
    output_path = Path(args.output).resolve()

    assert data_root.exists(), f"data root does not exist: {data_root}"
    assert args.samples_per_class >= 0, "--samples-per-class must be >= 0"

    selected_classes = load_selected_classes(class_json_path)
    x_test, y_test, picked_paths = build_arrays(
        data_root=data_root,
        selected_classes=selected_classes,
        samples_per_class=args.samples_per_class,
        resize_size=args.resize_size,
        input_size=args.input_size,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(output_path, x_test=x_test, y_test=y_test)
    manifest_path = save_manifest(output_path, selected_classes, picked_paths)

    print(f"saved npz to: {output_path}")
    print(f"saved manifest to: {manifest_path}")
    print(f"x_test shape: {x_test.shape}, dtype: {x_test.dtype}")
    print(f"y_test shape: {y_test.shape}, dtype: {y_test.dtype}")
    print(f"num_classes: {len(selected_classes)}")
    print(f"num_samples: {len(picked_paths)}")
    print(f"output size bytes: {output_path.stat().st_size}")


if __name__ == "__main__":
    main()
