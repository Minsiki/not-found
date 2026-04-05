import io
import base64
import numpy as np
from flask import Flask, request, jsonify, render_template
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

MAX_IMAGE_SIZE = 16 * 1024 * 1024  # 16MB
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "bmp", "tiff"}


def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def auto_brightness_contrast(img: Image.Image, clip_percent: float = 1.0) -> Image.Image:
    """Auto-levels: stretch histogram per channel."""
    img_array = np.array(img).astype(np.float32)
    result = np.zeros_like(img_array)
    channels = img_array.shape[2] if img_array.ndim == 3 else 1

    for c in range(channels):
        channel = img_array[:, :, c] if channels > 1 else img_array
        low = np.percentile(channel, clip_percent)
        high = np.percentile(channel, 100 - clip_percent)
        if high > low:
            stretched = (channel - low) / (high - low) * 255.0
            stretched = np.clip(stretched, 0, 255)
        else:
            stretched = channel
        if channels > 1:
            result[:, :, c] = stretched
        else:
            result = stretched

    return Image.fromarray(result.astype(np.uint8))


def auto_white_balance(img: Image.Image) -> Image.Image:
    """Gray world assumption: scale channels so mean equals overall mean."""
    img_array = np.array(img).astype(np.float32)
    if img_array.ndim < 3 or img_array.shape[2] < 3:
        return img

    r, g, b = img_array[:, :, 0], img_array[:, :, 1], img_array[:, :, 2]
    r_mean, g_mean, b_mean = r.mean(), g.mean(), b.mean()
    overall_mean = (r_mean + g_mean + b_mean) / 3

    if r_mean > 0:
        r = r * (overall_mean / r_mean)
    if g_mean > 0:
        g = g * (overall_mean / g_mean)
    if b_mean > 0:
        b = b * (overall_mean / b_mean)

    img_array[:, :, 0] = np.clip(r, 0, 255)
    img_array[:, :, 1] = np.clip(g, 0, 255)
    img_array[:, :, 2] = np.clip(b, 0, 255)

    return Image.fromarray(img_array.astype(np.uint8))


def auto_correct(img: Image.Image) -> Image.Image:
    """Apply full auto-correction pipeline."""
    # Convert to RGB (handles RGBA, palette, grayscale, etc.)
    if img.mode == "RGBA":
        background = Image.new("RGB", img.size, (255, 255, 255))
        background.paste(img, mask=img.split()[3])
        img = background
    elif img.mode != "RGB":
        img = img.convert("RGB")

    # 1. Auto white balance
    img = auto_white_balance(img)

    # 2. Auto brightness/contrast (histogram stretching)
    img = auto_brightness_contrast(img, clip_percent=0.5)

    # 3. Slight sharpening
    img = img.filter(ImageFilter.UnsharpMask(radius=1.5, percent=120, threshold=3))

    # 4. Slight vibrance boost via saturation
    enhancer = ImageEnhance.Color(img)
    img = enhancer.enhance(1.2)

    return img


def image_to_base64(img: Image.Image, fmt: str = "JPEG") -> str:
    buffer = io.BytesIO()
    save_fmt = fmt.upper()
    if save_fmt not in ("JPEG", "PNG", "WEBP"):
        save_fmt = "JPEG"
    if save_fmt == "JPEG":
        img.save(buffer, format=save_fmt, quality=92, optimize=True)
    else:
        img.save(buffer, format=save_fmt)
    buffer.seek(0)
    mime = "image/jpeg" if save_fmt == "JPEG" else f"image/{save_fmt.lower()}"
    encoded = base64.b64encode(buffer.read()).decode("utf-8")
    return f"data:{mime};base64,{encoded}"


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/correct", methods=["POST"])
def correct_image():
    if "image" not in request.files:
        return jsonify({"error": "이미지 파일이 없습니다."}), 400

    file = request.files["image"]
    if file.filename == "":
        return jsonify({"error": "파일이 선택되지 않았습니다."}), 400
    if not allowed_file(file.filename):
        return jsonify({"error": "지원하지 않는 파일 형식입니다. (jpg, png, webp, bmp, tiff 지원)"}), 400

    file_bytes = file.read()
    if len(file_bytes) > MAX_IMAGE_SIZE:
        return jsonify({"error": "파일 크기가 16MB를 초과합니다."}), 400

    try:
        original = Image.open(io.BytesIO(file_bytes))
        original.verify()
    except Exception:
        return jsonify({"error": "유효하지 않은 이미지 파일입니다."}), 400

    original = Image.open(io.BytesIO(file_bytes))

    # Limit max dimension to 4000px to keep processing fast
    max_dim = 4000
    if max(original.size) > max_dim:
        original.thumbnail((max_dim, max_dim), Image.LANCZOS)

    corrected = auto_correct(original)

    # Convert original to RGB for consistent display
    orig_display = original
    if orig_display.mode not in ("RGB", "RGBA"):
        orig_display = orig_display.convert("RGB")

    return jsonify({
        "original": image_to_base64(orig_display.convert("RGB"), "JPEG"),
        "corrected": image_to_base64(corrected, "JPEG"),
        "size": {"width": corrected.width, "height": corrected.height},
    })


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
