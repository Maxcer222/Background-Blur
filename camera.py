import ctypes
import uuid
from contextlib import ExitStack

import numpy as np

ptr = ctypes.c_void_p
uint = ctypes.c_uint32
hr = ctypes.c_int32
ref = ctypes.byref
P = ctypes.POINTER

mfplat = ctypes.WinDLL("mfplat.dll")
mf = ctypes.WinDLL("mf.dll")
mfreadwrite = ctypes.WinDLL("mfreadwrite.dll")
com = ctypes.WinDLL("ole32.dll")

MF_VERSION = 0x00020070
VIDEO_STREAM = 0xFFFFFFFC


def guid(text):
    return ctypes.create_string_buffer(uuid.UUID(text).bytes_le, 16)


def method(index, name, *arguments):
    return ctypes.WINFUNCTYPE(hr, *arguments)(index, name)


def check(status, operation):
    if status < 0:
        raise RuntimeError(f"{operation}: Windows error 0x{status & 0xFFFFFFFF:08X}")


com.CoInitializeEx.argtypes = [ptr, uint]
com.CoInitializeEx.restype = hr
com.CoTaskMemFree.argtypes = [ptr]
com.CoTaskMemFree.restype = None

mfplat.MFStartup.argtypes = [uint, uint]
mfplat.MFStartup.restype = hr
mfplat.MFShutdown.restype = hr
mfplat.MFCreateAttributes.argtypes = [P(ptr), uint]
mfplat.MFCreateAttributes.restype = hr
mfplat.MFCreateMediaType.argtypes = [P(ptr)]
mfplat.MFCreateMediaType.restype = hr

mf.MFEnumDeviceSources.argtypes = [ptr, P(P(ptr)), P(uint)]
mf.MFEnumDeviceSources.restype = hr

mfreadwrite.MFCreateSourceReaderFromMediaSource.argtypes = [ptr, ptr, P(ptr)]
mfreadwrite.MFCreateSourceReaderFromMediaSource.restype = hr

source_type = guid("c60ac5fe-252a-478f-a0ef-bc8fa5f7cad3")
video_capture = guid("8ac3587a-4ae7-42d8-99e0-0a6013eef90f")
media_source_iid = guid("279a808d-aec7-40c8-9c6b-a6b492c78a66")
video_processing = guid("fb394f3d-ccf1-42ee-bbb3-f9b845d5681d")
manual_shutdown = guid("56b67165-219e-456d-a22e-2d3004c7fe56")
major_type = guid("48eba18e-f8c9-4687-bf11-0a74c9f96a8f")
subtype = guid("f7e34c9a-42e8-4714-b74b-cb29d72c35e5")
video_type = guid("73646976-0000-0010-8000-00aa00389b71")
rgb32_type = guid("00000016-0000-0010-8000-00aa00389b71")
frame_size = guid("1652c33d-d6b2-4012-b834-72030849a37d")
default_stride = guid("644b4e48-1e02-4516-b0eb-c0a91ca9d49a")
buffer_2d_id = guid("7dc9d5f9-9ed9-44ec-9bbf-0600bb589fbb")

release = ctypes.WINFUNCTYPE(ctypes.c_uint32)(2, "Release")
query_interface = method(0, "QueryInterface", ptr, P(ptr))

get_uint = method(7, "GetUINT32", ptr, P(uint))
get_uint64 = method(8, "GetUINT64", ptr, P(ctypes.c_uint64))
set_uint = method(21, "SetUINT32", ptr, uint)
set_guid = method(24, "SetGUID", ptr, ptr)

activate = method(33, "ActivateObject", ptr, P(ptr))
shutdown_device = method(34, "ShutdownObject")

get_format = method(6, "GetCurrentMediaType", uint, P(ptr))
set_format = method(7, "SetCurrentMediaType", uint, ptr, ptr)
read_sample = method(
    9, "ReadSample", uint, uint, P(uint), P(uint), P(ctypes.c_int64), P(ptr)
)

get_buffer = method(41, "ConvertToContiguousBuffer", P(ptr))

lock_2d = method(3, "Lock2D", P(ptr), P(ctypes.c_int32))
unlock_2d = method(4, "Unlock2D")

lock_buffer = method(3, "Lock", P(ptr), P(uint), P(uint))
unlock_buffer = method(4, "Unlock")


class Camera:
    # Opens the webcam once and returns frames 

    def __init__(self):
        self.stack = ExitStack()
        self.reader = None
        self.width = 0
        self.height = 0
        self.stride = None

    def open(self):
        check(com.CoInitializeEx(None, 2), "COM initialization")
        self.stack.callback(com.CoUninitialize)
        try:
            self._open()
        except Exception:
            self.stack.close()
            raise

    def _open(self):
        s = self.stack
        check(mfplat.MFStartup(MF_VERSION, 0), "Media Foundation startup")
        s.callback(mfplat.MFShutdown)

        store = ptr()
        check(mfplat.MFCreateAttributes(ref(store), 1), "Creating device filter")
        s.callback(release, store)
        check(set_guid(store, source_type, video_capture), "Webcam filter")

        devices = P(ptr)()
        count = uint()
        check(mf.MFEnumDeviceSources(store, ref(devices), ref(count)), "Searching cameras")
        s.callback(com.CoTaskMemFree, devices)
        for i in range(count.value):
            s.callback(release, ptr(devices[i]))
        if count.value == 0:
            raise RuntimeError("Windows did not find a webcam")

        first_device = ptr(devices[0])
        source = ptr()
        check(activate(first_device, media_source_iid, ref(source)), "Opening camera")
        s.callback(release, source)
        s.callback(shutdown_device, first_device)

        options = ptr()
        check(mfplat.MFCreateAttributes(ref(options), 2), "Creating reader options")
        s.callback(release, options)
        check(set_uint(options, video_processing, 1), "Enabling RGB conversion")
        check(set_uint(options, manual_shutdown, 1), "Manual camera shutdown")

        reader = ptr()
        check(
            mfreadwrite.MFCreateSourceReaderFromMediaSource(source, options, ref(reader)),
            "Creating reader",
        )
        s.callback(release, reader)
        self.reader = reader

        requested = ptr()
        check(mfplat.MFCreateMediaType(ref(requested)), "Creating media type")
        try:
            check(set_guid(requested, major_type, video_type), "Selecting video")
            check(set_guid(requested, subtype, rgb32_type), "Selecting RGB32")
            check(set_format(reader, VIDEO_STREAM, None, requested), "Setting format")
        finally:
            release(requested)

        actual = ptr()
        check(get_format(reader, VIDEO_STREAM, ref(actual)), "Reading format")
        try:
            size = ctypes.c_uint64()
            check(get_uint64(actual, frame_size, ref(size)), "Reading frame size")
            self.width = size.value >> 32
            self.height = size.value & 0xFFFFFFFF
            stride = uint()
            if get_uint(actual, default_stride, ref(stride)) >= 0:
                self.stride = ctypes.c_int32(stride.value).value
        finally:
            release(actual)

        if not self.width or not self.height:
            raise RuntimeError("Camera returned a zero frame size")

    def read(self):
       
        sample = ptr()
        flags = uint()
        check(
            read_sample(self.reader, VIDEO_STREAM, 0, None, ref(flags), None, ref(sample)),
            "Reading frame",
        )
        if flags.value & 1:
            raise RuntimeError("Camera reported a video stream error")
        if flags.value & 2:
            raise RuntimeError("Video stream ended")
        if not sample.value:
            return None

        width, height = self.width, self.height
        with ExitStack() as cleanup:
            cleanup.callback(release, sample)

            pixel_buffer = ptr()
            check(get_buffer(sample, ref(pixel_buffer)), "Getting pixels")
            cleanup.callback(release, pixel_buffer)

            plane = ptr()
            first = ptr()
            pitch = ctypes.c_int32()

            if query_interface(pixel_buffer, buffer_2d_id, ref(plane)) >= 0:
                cleanup.callback(release, plane)
                check(lock_2d(plane, ref(first), ref(pitch)), "Reading frame rows")
                cleanup.callback(unlock_2d, plane)
                start = first.value
            else:
                pitch.value = self.stride if self.stride else -(width * 4)
                length = uint()
                check(lock_buffer(pixel_buffer, ref(first), None, ref(length)), "Reading buffer")
                cleanup.callback(unlock_buffer, pixel_buffer)
                if length.value < (height - 1) * abs(pitch.value) + width * 4:
                    raise RuntimeError("Buffer is too small for the frame size")
                start = first.value
                if start and pitch.value < 0:
                    start += (height - 1) * abs(pitch.value)

            if not start or abs(pitch.value) < width * 4:
                raise RuntimeError("Camera returned an invalid buffer")

            data = b"".join(
                ctypes.string_at(start + y * pitch.value, width * 4)
                for y in range(height)
            )

        bgrx = np.frombuffer(data, dtype=np.uint8).reshape(height, width, 4)
        return np.ascontiguousarray(bgrx[:, :, 2::-1])

    def close(self):
        self.stack.close()