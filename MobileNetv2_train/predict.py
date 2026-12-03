import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib import font_manager
import torch
from PIL import Image
from torchvision import transforms

from mobilenetv2 import MobileNetV2


def parse_args():
    parser = argparse.ArgumentParser(description="Predict image class with a trained MobileNetV2 model.")
    parser.add_argument("--img-path", default="ba.jpg", help="Input image path.")
    parser.add_argument("--weights", default="MobileNetV2_5cls_96.pth", help="Model weights path.")
    parser.add_argument("--class-json", default="class_indices_5cls.json", help="Class index mapping path.")
    parser.add_argument("--input-size", type=int, default=96, help="Model input image size.")
    parser.add_argument(
        "--resize-size",
        type=int,
        default=None,
        help="Resize shorter side before center crop. Defaults to round(input_size / 0.875).",
    )
    parser.add_argument("--topk", type=int, default=5, help="Show top-k predictions.")
    return parser.parse_args()


def configure_matplotlib_font():
    available_fonts = {font.name for font in font_manager.fontManager.ttflist}
    for font_name in ("Microsoft YaHei", "SimHei", "SimSun", "Arial Unicode MS"):
        if font_name in available_fonts:
            plt.rcParams["font.sans-serif"] = [font_name]
            break
    plt.rcParams["axes.unicode_minus"] = False


def main():
    args = parse_args()
    device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    configure_matplotlib_font()
    resize_size = args.resize_size or int(round(args.input_size / 0.875))

    data_transform = transforms.Compose(
        [
            transforms.Resize(resize_size),
            transforms.CenterCrop(args.input_size),
            transforms.ToTensor(),
            transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
        ]
    )

    img_path = Path(args.img_path)
    assert img_path.exists(), f"file does not exist: {img_path}"
    img = Image.open(img_path).convert("RGB")
    plt.imshow(img)
    img = data_transform(img)
    img = torch.unsqueeze(img, dim=0)

    json_path = Path(args.class_json)
    assert json_path.exists(), f"file does not exist: {json_path}"
    with open(json_path, "r", encoding="utf-8") as f:
        class_indict = json.load(f)

    model = MobileNetV2(num_classes=len(class_indict)).to(device)
    model_weight_path = Path(args.weights)
    assert model_weight_path.exists(), f"file does not exist: {model_weight_path}"
    model.load_state_dict(torch.load(model_weight_path, map_location=device))
    model.eval()

    with torch.no_grad():
        output = torch.squeeze(model(img.to(device))).cpu()
        predict = torch.softmax(output, dim=0)
        predict_cla = torch.argmax(predict).item()

    print_res = f"class: {class_indict[str(predict_cla)]}   prob: {predict[predict_cla].item():.3f}"
    plt.title(print_res)

    topk = min(args.topk, len(predict))
    top_probs, top_indices = torch.topk(predict, k=topk)
    for prob, idx in zip(top_probs.tolist(), top_indices.tolist()):
        print(f"class: {class_indict[str(idx)]}   prob: {prob:.3f}")

    plt.show()


if __name__ == "__main__":
    main()
