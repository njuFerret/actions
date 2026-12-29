"""解析 libraries_version.txt，生成 GitHub Actions 矩阵所需输出。

支持逗号分隔的多值配置（llvm / openssl / mingw），单值写法保持兼容。
可通过环境变量（来自 workflow_dispatch 输入）覆盖对应配置项：
    LLVM_VERSIONS / OPENSSL_VERSIONS / MINGW
非空即完全覆盖，留空则使用配置文件中的值。
"""
import json
import os
import pathlib
import sys

base_dir = pathlib.Path(__file__).parent
version_file = base_dir.parent / "libraries_version.txt"
version_folder = base_dir.parent.joinpath("versions")
version_folder.mkdir(exist_ok=True, parents=True)

# 支持多值的键
LIST_KEYS = {"llvm", "openssl", "mingw"}
# 保持单值的键
SCALAR_KEYS = {"qt", "install_prefix", "cmake"}

config = {}
for line in version_file.open("r", encoding="utf-8").readlines():
    if line.startswith("#") or line.strip() == "":
        continue
    # 行内注释
    line = line[: line.find("#")].strip() if "#" in line else line.strip()
    if not line:
        continue
    lib, version = line.split("=", 1)
    lib = lib.strip()
    version = version.strip()
    if lib in LIST_KEYS:
        values = [v.strip() for v in version.split(",") if v.strip()]
        # 去重并保持顺序
        seen = set()
        config[lib] = [v for v in values if not (v in seen or seen.add(v))]
    else:
        config[lib] = version


def apply_override(key, env_name):
    value = os.environ.get(env_name, "").strip()
    if not value:
        return
    values = [v.strip() for v in value.split(",") if v.strip()]
    seen = set()
    config[key] = [v for v in values if not (v in seen or seen.add(v))]


apply_override("llvm", "LLVM_VERSIONS")
apply_override("openssl", "OPENSSL_VERSIONS")
apply_override("mingw", "MINGW")

for key in ("llvm", "openssl", "mingw"):
    if not config.get(key):
        sys.exit(f"error: '{key}' 未配置或为空")

if not config.get("llvm_openssl"):
    sys.exit("error: 'llvm_openssl' 未配置或为空（编译 llvm 时使用的 openssl 版本）")


def dump_json(key):
    return json.dumps(config[key], ensure_ascii=False, separators=(",", ":"))


outputs = {
    "llvm-versions": dump_json("llvm"),
    "openssl-versions": dump_json("openssl"),
    "mingw-list": dump_json("mingw"),
    "llvm-openssl": config.get("llvm_openssl", ""),
    "qt-version": config.get("qt", ""),
    "install-prefix": config.get("install_prefix", ""),
}

# 同时写入 versions/ 目录便于排查
for name, value in outputs.items():
    version_folder.joinpath(name).write_text(value, encoding="utf-8")

for name, value in outputs.items():
    print(f"{name}={value}")

github_output = os.environ.get("GITHUB_OUTPUT")
if github_output:
    with open(github_output, "a", encoding="utf-8") as f:
        for name, value in outputs.items():
            f.write(f"{name}={value}\n")
