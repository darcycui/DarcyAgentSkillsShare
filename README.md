# skillshare

本目录是 [Skillshare](https://github.com/runkids/skillshare) 的用户级（global）数据目录，用于集中存放 AI 技能（skills）与智能体（agents）源文件，并同步分发到各个 AI 编程工具。

路径：`%APPDATA%\skillshare`（即 `C:\Users\DarcyCH\AppData\Roaming\skillshare`）

## 目录结构

```text
skillshare/
├── config.yaml          # 全局配置文件（已被 .gitignore 忽略，不纳入 Git 管理）
├── version-check.json   # 版本检查缓存
├── .gitignore
├── skills/              # 技能源目录，每个子目录为一个技能（含 SKILL.md）
│   ├── .metadata.json   # 已安装技能的来源、版本与文件哈希记录
│   ├── skillshare/      # Skillshare 自身的技能说明
│   └── ...
├── agents/              # 智能体源目录（单文件 Markdown，当前可能不存在）
├── backups/             # 同步前的自动备份，按时间戳分目录
├── trash/               # 卸载技能后的回收站，可据此恢复
├── logs/
│   └── operations.log   # 操作日志（JSON Lines 格式）
└── ui/                  # 版本化 UI 资源，如 ui/0.38.7
```

## 配置说明（config.yaml）

- **sources**：技能与 agents 的本地源路径，当前指向本目录下的 `skills/`。
- **git_root**：Git 根目录范围，当前为 `root`。
- **mode**：同步模式，当前为 `merge`。
- **targets**：同步目标 AI 工具及其技能目录：

  | 目标 | 路径 |
  |------|------|
  | claude | `C:\Users\DarcyCH\.claude\skills` |
  | codebuddy | `C:\Users\DarcyCH\.codebuddy\skills` |
  | copilot | `C:\Users\DarcyCH\.copilot\skills` |
  | deepseek-harness | `C:\Users\DarcyCH\.dsh\skills` |
  | opencode | `C:\Users\DarcyCH\.config\opencode\skills` |
  | pi | `C:\Users\DarcyCH\.pi\agent\skills` |
  | qoder-cn | `C:\Users\DarcyCH\.qoder-cn\skills` |
  | universal | `C:\Users\DarcyCH\.agents\skills` |

- **ignore**：同步时忽略的文件/目录（`.DS_Store`、`.git/`、`__pycache__/`）。
- **audit**：安全审计配置，`block_threshold: CRITICAL` 表示仅在发现 CRITICAL 级别问题时阻止安装。

## 常用命令

```bash
# 查看状态、列表与差异
skillshare status --json
skillshare list --json
skillshare diff --json
skillshare doctor --json

# 将技能同步到所有目标
skillshare sync

# 安装技能（-g 表示用户级全局范围）
skillshare install owner/repo -s skill-a,skill-b -g

# 安装并通过审计后使用
skillshare audit
```

更多用法见 `skills/skillshare/SKILL.md` 及其 `references/` 目录，或执行 `skillshare <command> --help`。

## 注意事项

- `config.yaml` 被 `.gitignore` 忽略，不会随仓库提交；本目录的 Git 仓库仅追踪技能源文件。
- 卸载的技能会移入 `trash/`，而非直接删除文件系统；如需恢复或排查，可结合 `backups/` 与 `trash/` 处理。
- 同步前的备份位于 `backups/<时间戳>/`，操作记录位于 `logs/operations.log`。
