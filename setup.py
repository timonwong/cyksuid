import os
import os.path
import subprocess
import sys
import warnings
from typing import Any, Dict, List, Optional, Tuple, Union, cast

from setuptools import Extension, setup
from setuptools.command import build_ext

IS_DEBUG = os.getenv("CYKSUID_DEBUG", "") == "1"

ext_macros: List[Tuple[str, str]] = []
ext_include_dirs = []

if IS_DEBUG:
    print("Build in debug mode")
    # Adding cython line trace for coverage report
    ext_macros += ("CYTHON_TRACE_NOGIL", "1"), ("CYTHON_TRACE", "1")
    # Adding upper directory for supporting code coverage when running
    # tests inside the cython package
    ext_include_dirs += [".."]
    # Some extra info for cython compiler


try:
    from Cython.Build import cythonize

    HAS_CYTHON = True
except ImportError:
    HAS_CYTHON = False


def check_option(name: str) -> bool:
    cli_arg = "--" + name
    if cli_arg in sys.argv:
        sys.argv.remove(cli_arg)
        return True

    env_var = name.replace("-", "_").upper()
    if os.environ.get(env_var) in ("true", "1"):
        return True

    return False


def _missing_cpp_sources() -> bool:
    return any(
        not os.path.exists(path)
        for path in ("cyksuid/fast_base62.cpp", "cyksuid/_ksuid.cpp")
    )


if check_option("no-cython") or check_option("without-cython"):
    USE_CYTHON = False
elif (
    check_option("cython")
    or check_option("with-cython")
    or IS_DEBUG
    or _missing_cpp_sources()
):
    USE_CYTHON = True
else:
    USE_CYTHON = False

if USE_CYTHON and not HAS_CYTHON:
    if _missing_cpp_sources():
        raise RuntimeError(
            "Cython is required to build from .pyx sources when .cpp files are not present."
        )
    print("WARNING: Cython not installed. Building without Cython.")
    USE_CYTHON = False


if USE_CYTHON:
    suffix = ".pyx"
else:
    suffix = ".cpp"


ext_modules = [
    Extension(
        "cyksuid.fast_base62",
        sources=["cyksuid/fast_base62" + suffix, "cyksuid/cbase62.cc"],
        define_macros=ext_macros,
        include_dirs=ext_include_dirs,
        language="c++",
    ),
    Extension(
        "cyksuid._ksuid",
        sources=["cyksuid/_ksuid" + suffix],
        define_macros=ext_macros,
        include_dirs=ext_include_dirs,
        language="c++",
    ),
]


class BuildExt(build_ext.build_ext):
    def initialize_options(self) -> None:
        super().initialize_options()
        self.cython_kwargs: Optional[Dict[str, Any]] = None
        self.cython_compiler_directives: Optional[dict] = None
        self.extra_compile_args: List[str] = []
        self.extra_link_args: List[str] = []

    def finalize_options(self) -> None:
        if self.cython_kwargs is None:
            self.cython_kwargs = {
                "force": True,
            }
        if self.cython_compiler_directives is None:
            self.cython_compiler_directives = {
                "language_level": "3",
                "embedsignature": True,
                "binding": True,
            }

        if IS_DEBUG:
            self.cython_kwargs.update(
                {
                    "gdb_debug": True,
                    "annotate": True,
                }
            )
            self.cython_compiler_directives.update(
                {
                    "linetrace": True,
                    "profile": True,
                    "binding": True,
                }
            )

        if USE_CYTHON:
            # Cythonize before setuptools.build_ext.finalize_options populates
            # internal Extension attributes (_needs_stub, _full_name) on each ext.
            self.distribution.ext_modules = cythonize(
                self.distribution.ext_modules,
                compiler_directives=self.cython_compiler_directives,
                **cast(dict, self.cython_kwargs),
            )

        super().finalize_options()

    def build_extensions(self) -> None:
        is_msvc = self.compiler.compiler_type == "msvc"
        is_windows = sys.platform[:3] == "win"
        is_mingw = is_windows and (
            self.compiler.compiler_type.lower()
            in ["mingw32", "mingw64", "mingw", "msys", "msys2", "gcc", "g++"]
        )

        check_args: List[str] = []
        if sys.platform == "darwin":
            check_args += [
                "-Wno-deprecated-register",
            ]

        if is_msvc:
            self.extra_compile_args += [
                "/MT",
                "/O2",
                "/std:c++14",
            ]
        else:
            check_args += [
                "-Wno-write-strings",
                "-Wno-invalid-offsetof",
                "-Wno-sign-compare",
                "-Wno-unused-variable",
                "-Wno-shorten-64-to-32",
            ]
            self.add_extra_compile_args(check_args)

        if not is_mingw:
            self.add_highest_supported_cxx_standard()

        if not IS_DEBUG:
            self.add_O3()
            self.add_no_math_errno()
            self.add_no_trapping_math()
            if not is_windows:
                self.add_link_time_optimization()

        for e in self.extensions:
            e.extra_compile_args += self.extra_compile_args

        super().build_extensions()

    def add_extra_compile_args(self, args: List[str]) -> None:
        for arg in args:
            if self.test_supports_compile_arg(arg):
                self.extra_compile_args.append(arg)

    def add_highest_supported_cxx_standard(self):
        cxx17 = "-std=c++17"
        cxx14 = "-std=gnu++14"
        cxx11 = "-std=c++11"
        if self.test_supports_compile_arg(cxx17):
            self.extra_compile_args.append(cxx17)
        elif self.test_supports_compile_arg(cxx14):
            self.extra_compile_args.append(cxx14)
        elif self.test_supports_compile_arg(cxx11):
            self.extra_compile_args.append(cxx11)
        else:
            msg = "\n\n\nWarning: compiler does not support C++11, compilation of cyksuid might fail without it.\n\n\n"
            warnings.warn(msg)

    def add_O3(self):
        O3 = "-O3"
        if self.test_supports_compile_arg(O3):
            self.extra_compile_args.append(O3)

    def add_no_math_errno(self):
        arg_fnme = "-fno-math-errno"
        if self.test_supports_compile_arg(arg_fnme):
            self.extra_compile_args.append(arg_fnme)
            self.extra_link_args.append(arg_fnme)

    def add_no_trapping_math(self):
        arg_fntm = "-fno-trapping-math"
        if self.test_supports_compile_arg(arg_fntm):
            self.extra_compile_args.append(arg_fntm)
            self.extra_link_args.append(arg_fntm)

    def add_link_time_optimization(self):
        arg_lto = "-flto"
        if self.test_supports_compile_arg(arg_lto):
            self.extra_compile_args.append(arg_lto)
            self.extra_link_args.append(arg_lto)

    def test_supports_compile_arg(self, comm: Union[str, List[str]]) -> bool:
        if not hasattr(self.compiler, "compiler_cxx"):
            return False
        if not isinstance(comm, list):
            comm = [comm]

        is_supported = False

        try:
            if not isinstance(self.compiler.compiler_cxx, list):
                cmd = list(self.compiler.compiler_cxx)
            else:
                cmd = self.compiler.compiler_cxx
        except Exception as e:
            print("Error: could not get compiler_cxx: %s" % e)
            cmd = self.compiler.compiler_cxx

        print("--- Checking compiler support for option '%s'" % " ".join(comm), end="")
        fname = "cyksuid_compiler_testing.cpp"
        try:
            with open(fname, "w") as ftest:
                ftest.write("int main(int argc, char**argv) {return 0;}\n")

            val_good = subprocess.call(cmd + [fname])
            val = subprocess.call(cmd + comm + [fname])
            is_supported = val == val_good
        except Exception:
            is_supported = False
        finally:
            try:
                os.remove(fname)
            except Exception:
                pass
        print(" ... %s" % ("yes" if is_supported else "no"))
        return is_supported

setup(
    ext_modules=ext_modules,
    cmdclass={"build_ext": BuildExt},
)
