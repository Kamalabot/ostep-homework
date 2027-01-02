"""
Blender / Python C-ABI Bridge for blood_blender_sdk.dll

Run inside Blender (reads active mesh object):
    blender --background --python blender_bridge.py

Or run standalone with Python 3 (uses sample cube vertices):
    python blender_bridge.py
"""
import ctypes
from pathlib import Path


class Vec3(ctypes.Structure):
    _fields_ = [
        ("x", ctypes.c_double),
        ("y", ctypes.c_double),
        ("z", ctypes.c_double),
    ]


class MeshMetrics(ctypes.Structure):
    _fields_ = [
        ("vertex_count", ctypes.c_uint64),
        ("triangle_count", ctypes.c_uint64),
        ("min_x", ctypes.c_double),
        ("max_x", ctypes.c_double),
        ("min_y", ctypes.c_double),
        ("max_y", ctypes.c_double),
        ("min_z", ctypes.c_double),
        ("max_z", ctypes.c_double),
        ("within_budget", ctypes.c_uint32),
    ]


def load_blood_sdk() -> ctypes.CDLL:
    dll_path = Path(__file__).resolve().parent / "blood_blender_sdk.dll"
    lib = ctypes.CDLL(str(dll_path))

    lib.blood_thread_enter.argtypes = []
    lib.blood_thread_enter.restype = ctypes.c_int32

    lib.blood_thread_leave.argtypes = []
    lib.blood_thread_leave.restype = None

    lib.blood_sdk_version.argtypes = []
    lib.blood_sdk_version.restype = ctypes.c_uint32

    lib.blood_scale_vec3.argtypes = [ctypes.POINTER(Vec3), ctypes.c_double]
    lib.blood_scale_vec3.restype = Vec3

    lib.blood_analyze_mesh_bounds.argtypes = [
        ctypes.POINTER(ctypes.c_double),
        ctypes.c_size_t,
        ctypes.POINTER(ctypes.c_double),
        ctypes.c_size_t,
        ctypes.POINTER(ctypes.c_double),
        ctypes.c_size_t,
        ctypes.c_uint64,
        ctypes.c_uint64,
    ]
    lib.blood_analyze_mesh_bounds.restype = MeshMetrics
    return lib


def extract_vertices_from_blender_or_fallback():
    try:
        import bpy  # type: ignore

        obj = bpy.context.active_object
        if obj is None or obj.type != "MESH":
            bpy.ops.mesh.primitive_cube_add(size=2.0)
            obj = bpy.context.active_object
        mesh = obj.data
        xs = [v.co.x for v in mesh.vertices]
        ys = [v.co.y for v in mesh.vertices]
        zs = [v.co.z for v in mesh.vertices]
        tris = sum(max(1, len(p.vertices) - 2) for p in mesh.polygons)
        return f"Blender ({obj.name})", xs, ys, zs, tris
    except ImportError:
        xs = [-1.0, 1.0, 1.0, -1.0, -1.0, 1.0, 1.0, -1.0]
        ys = [-1.0, -1.0, 1.0, 1.0, -1.0, -1.0, 1.0, 1.0]
        zs = [0.0, 0.0, 0.0, 0.0, 2.0, 2.0, 2.0, 2.0]
        return "Standalone Cube Fallback", xs, ys, zs, 12


def main():
    lib = load_blood_sdk()
    lib.blood_thread_enter()
    try:
        ver = lib.blood_sdk_version()
        v = Vec3(1.5, -2.0, 4.0)
        scaled = lib.blood_scale_vec3(ctypes.byref(v), 2.0)

        source, xs, ys, zs, tris = extract_vertices_from_blender_or_fallback()
        n = len(xs)
        xs_arr = (ctypes.c_double * n)(*xs)
        ys_arr = (ctypes.c_double * n)(*ys)
        zs_arr = (ctypes.c_double * n)(*zs)

        metrics = lib.blood_analyze_mesh_bounds(
            xs_arr, n, ys_arr, n, zs_arr, n, tris, 50000
        )

        print(f"Loaded blood_blender_sdk.dll (version={ver})")
        print(f"Scaled Vec3: ({scaled.x}, {scaled.y}, {scaled.z})")
        print(
            f"Mesh [{source}]: verts={metrics.vertex_count}, tris={metrics.triangle_count}, "
            f"X=[{metrics.min_x}, {metrics.max_x}], Y=[{metrics.min_y}, {metrics.max_y}], "
            f"Z=[{metrics.min_z}, {metrics.max_z}], budget_ok={bool(metrics.within_budget)}"
        )
    finally:
        lib.blood_thread_leave()


if __name__ == "__main__":
    main()
