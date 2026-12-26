# 默认输入/输出目录变更设计（2026-12-19）

## 1. 背景与意图

原技能没有默认输入目录约定，最终成品默认写到 B 同目录 `<B目录>\<B原名>_合成.png`。用户的素材已按固定目录组织：

- `<父目录>\原图`：未处理的原始场景图 B；
- `<父目录>\Output\抠图`：抠图技能产出的透明底人像 A；
- `<父目录>\Output\合成`：合成成品输出目录。

本次变更让技能默认从上述目录取素材、把最终成品保存到 `<父目录>\Output\合成`，同时保持“原图只读、预览/报告在临时目录、显式路径可覆盖默认值”的既有原则。

`<父目录>` 指技能目录真实路径的上一级。在本机为 `C:\Users\DarcyCH\Documents\OpenCode`（含 `原图`、`Output`、`抠图skill`、`人像合成skill`）。

## 2. 已确认的决策

| 议题 | 决策 | 理由 |
|------|------|------|
| 默认输入如何生效 | 仅在 `SKILL.md` 约定默认输入目录；`compose.py` / `inspect_images.py` 的 A、B 路径参数仍为必填，由 AI 看图后显式传入 | 避免目录中有多张图时脚本自动配错人像与场景；看图门禁仍在选图之后执行 |
| 默认输入目录 | B（场景/原图）默认取自 `<父目录>\原图`；A（透明底人像）默认取自 `<父目录>\Output\抠图` | 与用户现有目录结构一致 |
| 用户未指定路径时如何选图 | 列出两个默认目录内容；若存在同名配对（如 `原图\P1033776.JPG` ↔ `Output\抠图\P1033776_抠图.png`）可作为默认候选向用户确认；有多张或无法配对时让用户选择，禁止擅自猜测 | 保持可控，符合“先确认输入” |
| 默认输出目录 | `<父目录>\Output\合成` | 与用户现有目录结构一致；首次使用时自动创建 |
| 默认输出文件名 | `<A主名去掉末尾 _抠图>__<B主名>_合成.png`；A 主名没有 `_抠图` 后缀或去掉后为空时保留 A 主名原样；重名自动追加 `_2`、`_3` | 同时体现 A、B 来源，便于区分同一场景的不同人像组合 |
| 显式路径与覆盖 | `--portrait`、`--background` 仍必填；`--output` 仍可覆盖默认输出路径（预览/报告仍写临时目录）；默认输出重名不覆盖，只有用户明确同意才传 `--force` | 保留预览微调与安全覆盖规则 |
| 全局安装副本 | 把 `C:\Users\DarcyCH\.config\opencode\skills\darcy-person-picture-composite-skill` 改为指向开发目录 `C:\Users\DarcyCH\Documents\OpenCode\人像合成skill` 的目录联接（Junction），并同步验证 | 安装副本为普通拷贝时其上一级是 `skills` 而不是 `OpenCode`，无法按“父目录”解析默认目录；Junction 让真实路径解析回开发目录，父目录恒为 `OpenCode` |

## 3. 非目标

- 不修改抠图技能 `darcy-person-picture-cut-skill` 及其默认输出位置。
- 不让 `compose.py` 支持省略 `--portrait` / `--background` 自动选文件。
- 不改变预览图、报告 JSON 默认/示例写入 `C:\Users\DarcyCH\AppData\Local\Temp\opencode\` 的约定。
- 不改变场景门禁、参数体系、质检指标与固定阶段流水线。
- 不改变原图 A/B 只读与 SHA-256 保护规则。

## 4. 技术方案

### 4.1 `scripts/core.py`

新增/调整：

- `default_output_dir(skill_dir: Path | None = None) -> Path`
  - `skill_dir` 省略时取 `Path(__file__).resolve().parent.parent`（即技能目录真实路径，Junction 会被解析）；返回 `Path(skill_dir).resolve().parent / "Output" / "合成"`。
- `default_output_stem(portrait_path, background_path) -> str`
  - 取 A、B 文件名主名（`Path.stem`）；若 A 主名以 `_抠图` 结尾且去掉后非空，则去掉该后缀；返回 `f"{a}__{b}_合成"`。
- `build_output_path(portrait_path, background_path, output=None, force=False, output_dir=None) -> Path`
  - `output` 非空：返回 `Path(output)`（显式路径优先）。
  - 否则输出目录取 `Path(output_dir)`，未给时取 `default_output_dir()`；文件名取 `default_output_stem(...) + ".png"`；非 `force` 时若已存在依次尝试 `_2`、`_3`……

### 4.2 `scripts/compose.py`

- 导入 `default_output_dir`，调用 `build_output_path(portrait_path, background_path, explicit_output, force, output_dir=default_output_dir())`。
- CLI 参数、成功/错误输出格式、场景门禁与 SHA-256 校验逻辑不变。

### 4.3 `SKILL.md`

- §2 明确 `<父目录>` 定义与真实路径解析（Junction 取目标真实路径）。
- 步骤 ① 写明默认输入目录与选图规则（列表、同名候选、多图让用户选、不得猜测；`--portrait/--background` 仍显式传入）。
- 步骤 ⑤、⑦ 与 §10 更新默认输出目录、默认文件名、示例及覆盖规则。
- 预览/报告仍写临时目录的说明保持不变。

### 4.4 全局安装副本

- 将全局安装目录替换为指向开发目录的 Junction（类似抠图技能的安装方式），使安装副本与开发目录内容一致，且脚本 `Path(__file__).resolve()` 解析到真实技能目录后父目录为 `C:\Users\DarcyCH\Documents\OpenCode`。

## 5. 验收标准

- `default_output_dir()` 对任意给定技能目录返回其上一级 `Output\合成`；本机默认调用返回 `C:\Users\DarcyCH\Documents\OpenCode\Output\合成`。
- A=`P1056508_抠图.png`、B=`P1033776.JPG` 时默认输出路径为 `<父目录>\Output\合成\P1056508__P1033776_合成.png`；重名自动 `_2`、`_3`。
- A 主名不含 `_抠图`（或恰好为 `_抠图`）时输出文件名保持 A 主名原样，不出现空名或异常。
- `compose_images` / `compose.py` 未传 `--output` 时写入默认输出目录（目录不存在时自动创建）；传 `--output` 时只写显式路径；默认输出目录不被预览测试污染。
- `SKILL.md` 含默认输入/输出目录约定、选图规则、新文件名格式与覆盖规则，旧默认“B 同目录 `<B原名>_合成.png`”描述已移除。
- 全局安装目录为 Junction 且目标为开发目录；通过安装路径调用脚本时默认输出目录解析为 `C:\Users\DarcyCH\Documents\OpenCode\Output\合成`；全部测试通过。

## 6. 对原设计文档的同步

原设计文档 `2026-12-18-darcy-person-picture-composite-skill-design.md` 中关于默认输出路径/文件名的条目（§2、§9.8、§10.2、FR-13、AC-4）同步更新为本次约定。
