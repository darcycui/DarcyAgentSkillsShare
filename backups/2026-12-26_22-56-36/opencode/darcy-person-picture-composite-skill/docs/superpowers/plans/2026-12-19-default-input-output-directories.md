# 默认输入/输出目录变更实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** 让技能默认从 `<父目录>\原图` 与 `<父目录>\Output\抠图` 选取素材，并把最终成品默认保存到 `<父目录>\Output\合成\<A去_抠图>__<B主名>_合成.png`。

**Architecture:** 选图约定写入 `SKILL.md`（CLI 仍显式传 A/B 路径）；默认输出目录与文件名逻辑集中在 `scripts/core.py` 的纯函数中，由 `scripts/compose.py` 调用；全局安装副本改为指向开发目录的 Junction，保证技能真实路径的上一级是 `C:\Users\DarcyCH\Documents\OpenCode`。

**Tech Stack:** Python 3.14、Pillow、numpy、pytest、PowerShell / Windows Junction。

**Spec:** `docs/superpowers/specs/2026-12-19-default-input-output-directories-design.md`

## Global Constraints

- 本机 `<父目录>` = `C:\Users\DarcyCH\Documents\OpenCode`；`<技能目录>` 取解析链接/Junction 后的真实路径。
- 默认输入目录：B 取 `<父目录>\原图`，A 取 `<父目录>\Output\抠图`；`--portrait`、`--background` 仍为必填参数。
- 默认输出目录：`<父目录>\Output\合成`；默认文件名 `<A主名去掉末尾_抠图>__<B主名>_合成.png`（A 去后缀后为空或本无 `_抠图` 时保留原主名）；重名追加 `_2`、`_3`；`--output` 显式路径优先；只有用户明确同意才传 `--force`。
- 预览与报告仍在 `C:\Users\DarcyCH\AppData\Local\Temp\opencode\`；原图 A/B 只读且 SHA-256 前后一致。
- 不修改抠图技能；不改变场景门禁、参数、流水线与质检逻辑；测试不得向真实 `C:\Users\DarcyCH\Documents\OpenCode\Output\合成` 写入文件。
- 全部产出文档使用中文；代码标识符保持英文；测试先写失败用例再写最小实现。
- 当前目录不是 git 仓库，计划中的“提交”步骤省略，改为运行测试与回读验证。

## Review Focus

- 两个默认目录里有多张图或无法同名配对时，`SKILL.md` 必须要求列出候选让用户选，不能擅自配对。
- A 文件名不以 `_抠图` 结尾，或主名恰好是 `_抠图` 时，输出文件名不能为空或丢失来源名。
- 默认输出目录首次使用时尚不存在时，合成写入必须自动创建目录并成功保存。
- 默认输出目录已有同名成品时必须自动追加 `_2`、`_3`，不得覆盖已有文件。
- 通过安装目录（Junction）调用脚本时，`default_output_dir()` 必须解析到 `C:\Users\DarcyCH\Documents\OpenCode\Output\合成`，而不是 `.config\opencode\skills\Output\合成`。

---

### Task 1: 默认输出路径核心函数

**Files:**
- Modify: `scripts/core.py`
- Test: `tests/test_core.py`

**Interfaces:**
- Consumes: 无（仅标准库 `pathlib.Path`）
- Produces:
  - `default_output_dir(skill_dir: Path | None = None) -> Path`
  - `default_output_stem(portrait_path: Path | str, background_path: Path | str) -> str`
  - `build_output_path(portrait_path: Path | str, background_path: Path | str, output: Path | None = None, force: bool = False, output_dir: Path | None = None) -> Path`

- [x] **Step 1: 写失败测试（`tests/test_core.py`）**

在 `tests/test_core.py` 导入 `default_output_dir, default_output_stem`，并把 `test_build_output_path_appends_sequence` 改为：

```python
def test_default_output_dir_is_parent_output_composite(tmp_path: Path) -> None:
    skill_dir = tmp_path / "OpenCode" / "人像合成skill"
    skill_dir.mkdir(parents=True)
    assert default_output_dir(skill_dir) == tmp_path / "OpenCode" / "Output" / "合成"
    root = Path(__file__).resolve().parent.parent.parent
    assert default_output_dir() == root / "Output" / "合成"


def test_default_output_stem_strips_cutout_suffix() -> None:
    assert default_output_stem("P1056508_抠图.png", "P1033776.JPG") == "P1056508__P1033776_合成"
    assert default_output_stem("人像 A.png", "场景 图.jpg") == "人像 A__场景 图_合成"
    assert default_output_stem("_抠图.png", "场景 图.jpg") == "_抠图__场景 图_合成"
    assert default_output_stem("abc_抠图_抠图.png", "B.png") == "abc_抠图__B_合成"


def test_build_output_path_appends_sequence(tmp_path: Path) -> None:
    portrait = tmp_path / "素材" / "人像 A.png"
    bg = tmp_path / "素材" / "风景 图.jpg"
    out_dir = tmp_path / "Output" / "合成"
    first = build_output_path(portrait, bg, None, False, out_dir)
    assert first == out_dir / "人像 A__风景 图_合成.png"
    first.parent.mkdir(parents=True)
    first.write_bytes(b"x")
    assert build_output_path(portrait, bg, None, False, out_dir) == out_dir / "人像 A__风景 图_合成_2.png"
    assert build_output_path(portrait, bg, None, True, out_dir) == first
    explicit = tmp_path / "指定.png"
    assert build_output_path(portrait, bg, explicit, False, out_dir) == explicit
```

- [x] **Step 2: 运行测试确认失败**

Run: `& ".\.venv\Scripts\python.exe" -m pytest tests/test_core.py -k "default_output or build_output" -v`
Expected: FAIL（`ImportError: cannot import name 'default_output_dir'`）。

- [x] **Step 3: 在 `scripts/core.py` 实现三个函数**

- `default_output_dir`：`base = Path(skill_dir).resolve() if skill_dir is not None else Path(__file__).resolve().parent.parent`，返回 `base.parent / "Output" / "合成"`。
- `default_output_stem`：`a = Path(portrait_path).stem`；若 `a.endswith("_抠图") and len(a) > len("_抠图")` 则 `a = a[:-len("_抠图")]`；返回 `f"{a}__{Path(background_path).stem}_合成"`。
- `build_output_path`：有 `output` 直接返回 `Path(output)`；否则目录取 `Path(output_dir) if output_dir is not None else default_output_dir()`，基础文件名 `default_output_stem(...) + ".png"`；`force` 直接返回基础路径，否则存在时循环追加 `_{index}`（从 2 开始）。

- [x] **Step 4: 运行测试确认通过**

Run: `& ".\.venv\Scripts\python.exe" -m pytest tests/test_core.py -v`
Expected: 全部 PASS。

---

### Task 2: compose 接入默认输出目录并隔离测试写入

**Files:**
- Modify: `scripts/compose.py`
- Test: `tests/test_compose_cli.py`、`tests/test_integration.py`、`tests/test_performance.py`

**Interfaces:**
- Consumes: Task 1 的 `build_output_path(portrait_path, background_path, output=None, force=False, output_dir=None)` 与 `default_output_dir() -> Path`
- Produces: `compose_images` 未传 `output_path` 时写到 `default_output_dir()` 下；`compose.py` CLI 行为不变（`--output` 可覆盖）

- [x] **Step 1: 写/改失败测试**

`tests/test_compose_cli.py`：
- 导入 `scripts.compose as compose_module` 与 `scripts.core.default_output_dir`。
- `test_compose_images_success_report_and_output_file`：monkeypatch `compose_module.default_output_dir` 返回 `tmp_path / "新目录" / "Output" / "合成"`；期望 `result["output"] == str((tmp_path / "新目录" / "Output" / "合成" / "人像 A__场景 图_合成.png").resolve())`；断言 B 所在目录未产生 `_合成` 文件且默认目录被自动创建。
- `test_compose_images_sequence_force_and_input_protection`：同样 monkeypatch 默认输出目录；断言第 1 个文件名 `人像 A__场景 图_合成.png`、第 2 个 `人像 A__场景 图_合成_2.png`，且二者都在该默认输出目录内；保留显式 `--output`、`--force`、输入保护断言。
- `test_compose_images_scene_gate_rejects_before_any_output` 与 `test_compose_images_invalid_inputs_raise_user_error_no_output`：monkeypatch 默认输出目录到 `tmp_path / "不应创建"`，断言失败后该目录不存在。
- 新增 `test_main_explicit_output_overrides_default_dir`：monkeypatch 默认输出目录；调用 `main([... "--output", str(explicit)])`；断言 `explicit` 存在且默认目录无文件。
- 新增 `test_main_default_output_uses_default_dir`：monkeypatch 默认输出目录；调用 `main` 不传 `--output`；断言 stdout 含 `已保存: <默认目录下 人像 A__场景 图_合成.png>`、文件存在且 B 目录无输出。

`tests/test_integration.py`：
- `test_compose_cli_subprocess_with_chinese_paths_and_report`：传入 `--output` 指向 `tmp_path / "输出 目录" / "成品 结果.png"`，断言 stdout `已保存:` 该绝对路径、文件/报告存在、原图未改；不再依赖默认输出目录。
- `test_compose_cli_subprocess_missing_plan_and_gate`：两次调用都传入 `--output` 指向 `tmp_path / "不应产生.png"`，断言退出码 1、错误信息与文件不存在。

`tests/test_performance.py`：
- `_compose_case` 调用 `compose_images(portrait_path, bg_path, plan, output_path=case / "合成结果.png")`，避免写入真实默认目录。

- [x] **Step 2: 运行相关测试确认失败**

Run: `& ".\.venv\Scripts\python.exe" -m pytest tests/test_compose_cli.py tests/test_integration.py -v`
Expected: FAIL（输出仍落到 B 同目录 / 文件名仍为 `场景 图_合成.png` / monkeypatch 未生效）。

- [x] **Step 3: 修改 `scripts/compose.py`**

- 从 `scripts.core` 额外导入 `default_output_dir`。
- 把 `out_path = build_output_path(background_path, explicit_output, force)` 改为 `out_path = build_output_path(portrait_path, background_path, explicit_output, force, output_dir=default_output_dir())`（通过模块属性调用 `default_output_dir()`，便于测试 monkeypatch）。

- [x] **Step 4: 运行测试确认通过**

Run: `& ".\.venv\Scripts\python.exe" -m pytest tests/test_compose_cli.py tests/test_integration.py -v`
Expected: 全部 PASS。

---

### Task 3: 更新 `SKILL.md` 默认目录约定与文档测试

**Files:**
- Modify: `SKILL.md`
- Test: `tests/test_skill_docs.py`

**Interfaces:**
- Consumes: Task 1/2 确定的默认目录与文件名格式
- Produces: 文档约定与 CLI 行为一致

- [x] **Step 1: 写失败测试（`tests/test_skill_docs.py`）**

在 `test_skill_frontmatter_workflow_and_keywords` 的 `required` 中追加：

```python
"<父目录>", "原图", r"Output\抠图", r"Output\合成",
"A主名去掉末尾", "__", "同名", "让用户选",
```

新增：

```python
def test_skill_default_directories_replace_old_same_dir_rule() -> None:
    text = _text(SKILL)
    assert r"<B目录>\<B原名>_合成.png" not in text
    assert "默认写到 B 同目录" not in text
    assert r"<父目录>\Output\合成" in text
    assert r"<父目录>\Output\抠图" in text
    assert r"<父目录>\原图" in text
    assert "P1056508__P1033776_合成.png" in text
    assert "Junction" in text or "目录联接" in text
```

- [x] **Step 2: 运行测试确认失败**

Run: `& ".\.venv\Scripts\python.exe" -m pytest tests/test_skill_docs.py -v`
Expected: FAIL（缺少新关键词且仍存在旧默认输出描述）。

- [x] **Step 3: 修改 `SKILL.md`**

- §2 环境检查：说明 `<技能目录>` 若为链接/Junction 取真实路径；`<父目录>` = 真实技能目录的上一级（本机 `C:\Users\DarcyCH\Documents\OpenCode`）；列出默认目录：`<父目录>\原图`（B）、`<父目录>\Output\抠图`（A）、`<父目录>\Output\合成`（成品）。
- 步骤 ① 确认输入：用户指定路径优先；未指定时列出两个默认输入目录；存在同名配对（如 `原图\P1033776.JPG` 与 `Output\抠图\P1033776_抠图.png`）可作为默认候选向用户确认；有多张或无法配对时列出候选让用户选，不得擅自猜测；选定后仍以绝对路径显式传给 `--portrait`、`--background`。
- 步骤 ⑤ 预览：保留临时目录预览命令与 `--force` 约束，并注明最终成品未传 `--output` 时默认写到 `<父目录>\Output\合成`。
- 步骤 ⑦ 定稿与汇报：默认输出文件名为 `<A主名去掉末尾 _抠图>__<B主名>_合成.png`（A 主名无 `_抠图` 后缀或去掉后为空时保留原样），示例 `P1056508_抠图.png` + `P1033776.JPG` → `P1056508__P1033776_合成.png`；重名自动 `_2`、`_3`；`--output` 可覆盖默认路径；不覆盖已有文件，除非用户明确同意才传 `--force`。
- §10 常见失败“输出已存在”行同步为默认输出到 `<父目录>\Output\合成` 并自动追加 `_2`、`_3`。
- 全文搜索并替换旧默认输出描述 `<B目录>\<B原名>_合成.png` 与“默认写到 B 同目录”，确保不残留。

- [x] **Step 4: 运行文档测试确认通过**

Run: `& ".\.venv\Scripts\python.exe" -m pytest tests/test_skill_docs.py -v`
Expected: 全部 PASS。

---

### Task 4: 全局安装副本改为 Junction 并验证

**Files:**
- Modify（文件系统）: `C:\Users\DarcyCH\.config\opencode\skills\darcy-person-picture-composite-skill`（由普通拷贝替换为指向 `C:\Users\DarcyCH\Documents\OpenCode\人像合成skill` 的 Junction）

**Interfaces:**
- Consumes: Task 1~3 完成后的开发目录
- Produces: 全局安装路径可见更新后的文件，且安装路径解析真实父目录为 `C:\Users\DarcyCH\Documents\OpenCode`

- [x] **Step 1: 删除安装副本前核对开发版环境与旧安装内容**

Run:
```powershell
Test-Path "C:\Users\DarcyCH\Documents\OpenCode\人像合成skill\.venv\Scripts\python.exe"
& "C:\Users\DarcyCH\Documents\OpenCode\人像合成skill\.venv\Scripts\python.exe" -c "import PIL, numpy, scipy, skimage, pytest; print('dev-venv-ok')"
Get-Item "C:\Users\DarcyCH\.config\opencode\skills\darcy-person-picture-composite-skill" | Select-Object FullName, LinkType, Attributes
```
Expected: 开发 `.venv` 可用（输出 `dev-venv-ok`）；旧安装目录 `LinkType` 为空（普通目录）。

- [x] **Step 2: 替换为 Junction**

```powershell
$install = "C:\Users\DarcyCH\.config\opencode\skills\darcy-person-picture-composite-skill"
$target = "C:\Users\DarcyCH\Documents\OpenCode\人像合成skill"
Remove-Item -LiteralPath $install -Recurse -Force
cmd /c mklink /J "$install" "$target"
Get-Item $install | Select-Object FullName, LinkType, Target | Format-List
```
Expected: `LinkType: Junction`，`Target: C:\Users\DarcyCH\Documents\OpenCode\人像合成skill`。

- [x] **Step 3: 通过安装路径验证默认输出目录与文件同步**

Run（工作目录设为安装路径）：
```powershell
& "C:\Users\DarcyCH\.config\opencode\skills\darcy-person-picture-composite-skill\.venv\Scripts\python.exe" -c "from scripts.core import default_output_dir; print(default_output_dir())"
```
Expected: 输出 `C:\Users\DarcyCH\Documents\OpenCode\Output\合成`。

再核对安装路径下 `SKILL.md` 含新默认目录、`scripts/core.py` 含 `default_output_stem`，且与开发目录对应文件哈希一致。

- [x] **Step 4: 运行全部测试**

Run: `& ".\.venv\Scripts\python.exe" -m pytest -q`
Expected: 全部 PASS（包含性能测试）；检查 `C:\Users\DarcyCH\Documents\OpenCode\Output\合成` 未被测试写入新文件。

---

## 执行记录（2026-12-19，Native）

- Task 1 RED：`tests/test_core.py` 导入 `default_output_dir` 失败（`ImportError`）；GREEN：`tests/test_core.py` 18 passed。
- Task 2 RED：`tests/test_compose_cli.py`、`tests/test_integration.py` 共 9 failed（旧签名/旧默认输出）；GREEN：两文件 11 passed。
- Task 3 RED：`tests/test_skill_docs.py` 2 failed（缺默认目录关键词、仍含旧默认输出描述）；GREEN：6 passed。
- Task 4：开发 `.venv` 依赖导入正常（`dev-venv-ok`）；全局安装目录已替换为指向开发目录的 Junction；通过安装路径调用 `default_output_dir()` 返回 `C:\Users\DarcyCH\Documents\OpenCode\Output\合成`（`default_dir_ok=True`），`default_output_stem('P1056508_抠图.png', 'P1033776.JPG')` 返回 `P1056508__P1033776_合成`（`stem_ok=True`）；安装路径与开发目录 `SKILL.md`、`scripts/core.py` 哈希一致。
- 全量测试：`& ".\.venv\Scripts\python.exe" -m pytest -q` → `141 passed in 23.79s`；`Output\合成` 与 `Output\抠图` 仍为空目录，未被测试写入。
- 独立审阅：无 Critical / Important 缺陷；延迟 Minor 1 项——`build_output_path` 的“存在检查→写入”在并发进程同时使用默认输出目录时存在竞态窗口（变更前既有模式，单用户串行使用几乎不触发，本次不修复）。
