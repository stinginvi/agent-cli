# ReAct 状态流转图

## 图

```mermaid
stateDiagram-v2
    [*] --> THINKING

    THINKING --> FINAL: 解析到 Final Answer
    THINKING --> EXECUTE: 解析到 Action
    THINKING --> THINKING: 只有 Thought，提示继续
    THINKING --> REFLECT: 解析失败（连续 2 次则终止）

    EXECUTE --> OBSERVATION: 工具执行成功
    EXECUTE --> REFLECT: 工具返回 ok=false
    EXECUTE --> REFLECT: 同一动作出现第 2 次
    EXECUTE --> [*]: 同一动作出现第 3 次

    OBSERVATION --> THINKING: 追加 Observation，进入下一轮
    REFLECT --> THINKING: 追加反思提示，进入下一轮

    FINAL --> [*]
    THINKING --> [*]: 达到最大步数
```

## 状态说明

| 状态 | 含义 | 输入 | 输出 |
|---|---|---|---|
| `THINKING` | 模型输出一步 | 完整对话历史 | `Thought` + `Action` / `Final Answer` |
| `EXECUTE` | 执行工具 | Action + Action Input | 结构化结果 |
| `OBSERVATION` | 结果回填 | 工具结果 | `Observation: {...}` 消息 |
| `REFLECT` | 失败后反思 | 错误信息 | 反思提示消息 |
| `FINAL` | 正常结束 | Final Answer | 答案 |
| 终止 | 非正常结束 | — | 原因 + 已执行步骤 |

## 转移条件

| 从 | 到 | 条件 |
|---|---|---|
| THINKING | FINAL | 解析出 `Final Answer` |
| THINKING | EXECUTE | 解析出 `Action` 且参数合法 |
| THINKING | THINKING | 只有 `Thought`，没有动作 |
| THINKING | REFLECT | 抛 `ParseError` |
| EXECUTE | OBSERVATION | `dispatch` 返回 `ok=true` |
| EXECUTE | REFLECT | 返回 `ok=false`，或该动作第 2 次出现 |
| EXECUTE | 终止 | 该动作第 3 次出现 |
| THINKING | 终止 | 连续 2 次解析失败 / 步数用尽 |

## 四条终止条件

| 条件 | 计数位置 | 结果 |
|---|---|---|
| 出现 `Final Answer` | `parse_step` | `Phase.FINAL` |
| 达到 `max_steps` | 循环 range | `Phase.ABORTED` |
| 同一 `(action, input)` 第 3 次 | `seen` 字典 | `Phase.ABORTED` |
| 连续 2 次解析失败 | `parse_failures` | `Phase.ABORTED` |

## 和 tool_calls 版的区别

| | tool_calls 版 | ReAct 文本版 |
|---|---|---|
| 谁保证格式 | API 协议 | 提示词 + 解析器 |
| 解析失败 | 几乎不会 | 需要重试和兜底 |
| 思考过程 | 看不见 | `Thought` 明文 |
| 循环控制 | 只需步数上限 | 步数 + 重复 + 解析失败 |
| 适合 | 生产环境 | 调试、教学、模型无工具协议时 |

结论：**生产上用 tool_calls，理解原理用 ReAct**。
两者控制流是同一个，只是「模型怎么表达动作」不同。
