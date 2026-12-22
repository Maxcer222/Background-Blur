import numpy as np


def _blur_axis(img, radius, axis):
    k = 2 * radius + 1
    n = img.shape[axis]

    pad = [(0, 0)] * img.ndim
    pad[axis] = (radius, radius)
    padded = np.pad(img, pad, mode="edge")

    csum = np.cumsum(padded, axis=axis, dtype=np.float32)
    zero_shape = list(csum.shape)
    zero_shape[axis] = 1
    csum = np.concatenate([np.zeros(zero_shape, dtype=np.float32), csum], axis=axis)

    def part(a, b):
        index = [slice(None)] * img.ndim
        index[axis] = slice(a, b)
        return tuple(index)

    return (csum[part(k, k + n)] - csum[part(0, n)]) / k


def box_blur(image, radius):
    result = image.astype(np.float32)
    result = _blur_axis(result, radius, axis=0)
    result = _blur_axis(result, radius, axis=1)
    return result


def make_mask(frame, background, threshold):
    diff = np.abs(frame.astype(np.float32) - background).mean(axis=2)
    diff = box_blur(diff, 3)  
    mask = np.clip((diff - threshold) / 10.0, 0.0, 1.0)
    return box_blur(mask, 2)


def process_frame(frame, background, radius, threshold):
    f = frame.astype(np.float32)
    mask = make_mask(frame, background, threshold)[:, :, np.newaxis]

    blurred = box_blur(f, radius)
    blurred = box_blur(blurred, radius)  

    out = f * mask + blurred * (1.0 - mask)
    return np.clip(out, 0, 255).astype(np.uint8)