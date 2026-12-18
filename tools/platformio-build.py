# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#    http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""
Arduino

PlatformIO builder for Electronic Cats' Arduino core for the CH58x
(https://github.com/ElectronicCats/arduino-wch58x), used by platform-ch32v
with board_build.core = ch58x. It follows the core's platform.txt and the
variant's cflags.txt, includes.txt and ldflags.txt.

http://arduino.cc/en/Reference/HomePage
"""

from os.path import isdir, isfile, join
import sys

from platformio import util
from SCons.Script import DefaultEnvironment

env = DefaultEnvironment()
platform = env.PioPlatform()
board = env.BoardConfig()

FRAMEWORK_DIR = platform.get_package_dir("framework-arduino-wch58x")
assert isdir(FRAMEWORK_DIR)
CORE_DIR = join(FRAMEWORK_DIR, "cores", "arduino")
SDK_DIR = join(CORE_DIR, "ch583", "EVT", "EXAM", "SRC")

# boards.txt: build.variant=WCH583, build.board=WCH583
variant = board.get("build.arduino.ch58x.variant", "WCH583")
variants_dir = join("$PROJECT_DIR", board.get("build.variants_dir")) if board.get(
    "build.variants_dir", "") else join(FRAMEWORK_DIR, "variants")
VARIANT_DIR = join(variants_dir, variant)

machine_flags = [
    "-march=%s" % board.get("build.march"),
    "-mabi=%s" % board.get("build.mabi"),
    "-msmall-data-limit=8",
    "-mno-save-restore",
]

# The core is written for an older GCC (riscv-none-embed). GCC 14 made some
# of its warnings errors; -fpermissive makes them warnings again (C only;
# GCC 12 and older know it only for C++).
toolchain = platform.selected_toolchain(
    util.get_systype(), board.get("build.toolchain", ""), board.get("build.march", ""),
    board.get("build.gcc_version", ""), board.get("build.mcu", ""), env.get("PIOFRAMEWORK", []))
toolchain_package = "toolchain-riscv-xpack" if toolchain == "xpack" else "toolchain-riscv"
gcc_major = int(platform.get_package_version(toolchain_package).split(".")[1]) // 10000
if gcc_major >= 14:
    env.Append(CFLAGS=["-fpermissive"])

env.Append(
    ASFLAGS=machine_flags,
    ASPPFLAGS=[
        "-x", "assembler-with-cpp"
    ],

    # the variant's cflags.txt
    CFLAGS=[
        "-std=gnu11",
        "-fno-builtin",
    ],

    CCFLAGS=machine_flags + [
        "-Os",
        "-fmessage-length=0",
        "-fsigned-char",
        "-ffunction-sections",
        "-fdata-sections",
    ],

    CXXFLAGS=[
        "-std=gnu++17",
        "-fno-threadsafe-statics",
        "-fno-rtti",
        "-fno-exceptions",
        "-fno-use-cxa-atexit",
    ],

    # the variant's ldflags.txt and recipe.c.combine.pattern
    LINKFLAGS=machine_flags + [
        "-Os",
        "-nostartfiles",
        "-Wl,--gc-sections",
        "--specs=nano.specs",
        "--specs=nosys.specs",
        '-Wl,-Map="%s"' % join("${BUILD_DIR}", "${PROGNAME}.map"),
    ],

    CPPDEFINES=[
        ("ARDUINO", 10808),
        "ARDUINO_%s" % board.get("build.arduino.ch58x.board", "WCH583"),
        "ARDUINO_ARCH_WCH583",
        "ARDUINO_ARCH_WCH",
        ("F_CPU", 60000000),
    ],

    # The core and the variant, the WCH SDK folders of includes.txt, and
    # api/deprecated*. Not cores/arduino/api itself: its String.h would
    # stand in for <string.h> on case-insensitive file systems.
    CPPPATH=[
        CORE_DIR,
        join(CORE_DIR, "api", "deprecated"),
        join(CORE_DIR, "api", "deprecated-avr-comp"),
        join(CORE_DIR, "ch583"),
        join(CORE_DIR, "ch583", "EVT"),
        join(CORE_DIR, "ch583", "EVT", "EXAM"),
        SDK_DIR,
        join(SDK_DIR, "StdPeriphDriver"),
        join(SDK_DIR, "StdPeriphDriver", "inc"),
        join(SDK_DIR, "LIB"),
        join(SDK_DIR, "RVMSIS"),
        join(SDK_DIR, "HAL"),
        join(SDK_DIR, "HAL", "include"),
        VARIANT_DIR,
    ],

    LIBSOURCE_DIRS=[
        join(FRAMEWORK_DIR, "libraries")
    ],

    # compiler.wch in boards.txt: WCH's ISP (flash) and BLE libraries, by
    # path (-l can't name LIBCH58xBLE.a on a case-sensitive file system)
    LIBS=[env.File(join(VARIANT_DIR, "libs", "libISP583.a")),
          env.File(join(VARIANT_DIR, "libs", "LIBCH58xBLE.a"))],
)

env.Replace(
    SIZEPROGREGEX=r"^(?:\.text|\.data|\.rodata)\s+([0-9]+).*",
    SIZEDATAREGEXP=r"^(?:\.data|\.bss|\.noinit)\s+(\d+).*",
)

if not board.get("build.ldscript", ""):
    env.Replace(LDSCRIPT_PATH=join(VARIANT_DIR, "linker_script.ld"))
    if not isfile(env.subst(env["LDSCRIPT_PATH"])):
        sys.stderr.write("Error: Cannot find linker script %s\n" % env.subst(env["LDSCRIPT_PATH"]))
        env.Exit(1)

#
# Target: Build Core Library
#

# The startup code and the interrupt handlers must not be dropped from the
# archive (recipe.c.combine.pattern: --whole-archive).
env.Prepend(_LIBFLAGS="-Wl,--whole-archive ")
env.Append(_LIBFLAGS=" -Wl,--no-whole-archive -lc")

env.Prepend(LIBS=[env.BuildLibrary(join("$BUILD_DIR", "FrameworkArduino"), CORE_DIR)])
