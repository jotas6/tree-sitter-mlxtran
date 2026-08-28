from os.path import isfile

from setuptools import Extension, setup

sources = ["bindings/python/tree_sitter_mlxtran/binding.c", "src/parser.c"]
if isfile("src/scanner.c"):
    sources.append("src/scanner.c")

setup(
    ext_modules=[
        Extension(
            name="tree_sitter_mlxtran._binding",
            sources=sources,
            include_dirs=["src"],
            extra_compile_args=["-std=c11"],
            # The binding uses only stable-ABI calls, so it is built against the
            # limited API and one abi3 wheel per platform serves every supported
            # Python. 0x03090000 has to match `requires-python` and the
            # `py-limited-api` tag in pyproject.toml.
            define_macros=[("PY_SSIZE_T_CLEAN", None), ("Py_LIMITED_API", "0x03090000")],
            py_limited_api=True,
        )
    ]
)
