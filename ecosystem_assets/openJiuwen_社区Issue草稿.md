# openJiuwen 社区高质量 Issue 草稿（已基于 `openjiuwen==0.1.21` 实测复现）

> **用途**：对应复赛评分项「openJiuwen 生态贡献 · 2.2 issue / PR」。以下 3 份 Issue 均为团队在真实构建《百家安》多智能体后端过程中**亲身遇到并已本地实测验证**的工程痛点，绝非凑数水帖。
> **官方仓库提交入口**：
> - GitHub：https://github.com/openJiuwen-ai/agent-core/issues/new
> - GitCode / AtomGit（若 GitHub 慢可选）：https://gitcode.com/openJiuwen/agent-core/issues
>
> *(建议由韦昊、谢政茹、杨海英分别用自己的社区账号提交 1–2 个，全队凑齐 3–5 个真实公开链接写入 `ecosystem/ecosystem_report.md` 并把截图存入 `过程记录/04_生态贡献证明/`！)*

---

## Issue 1（Bug / 开发者体验）：`Workflow.set_start_comp("start", Start())` 省略 `inputs_schema` 时静默丢失全部工作流输入

**建议标题**：
`[Bug/DX] Workflow.set_start_comp("start", Start()) silently drops workflow inputs when inputs_schema is omitted`

**正文（直接复制粘贴）：**

```markdown
### Environment
- `openjiuwen`: `0.1.21`
- Python: `3.12.10` (Windows 11 & Ubuntu 22.04)

### Description
When building a `Workflow` with `wf.set_start_comp("start", Start())` without explicitly passing `inputs_schema`, calling `await wf.invoke(inputs={"msg": "hello"}, ...)` executes and completes with `WorkflowExecutionState.COMPLETED`, but downstream references `${start.msg}` silently resolve to empty/None instead of forwarding the top-level workflow inputs or raising a validation error.

For new developers following minimal workflow patterns, this silent data loss is difficult to debug because no warning or exception is emitted.

### Minimal Reproduction
```python
import asyncio
from openjiuwen.core.workflow import Workflow, WorkflowCard, Start, End, create_workflow_session

async def main():
    wf = Workflow(card=WorkflowCard(id="repro", name="repro", description="repro", version="0.1.0"))
    wf.set_start_comp("start", Start())  # inputs_schema omitted
    wf.set_end_comp("end", End(), inputs_schema={"msg": "${start.msg}"})
    wf.add_connection("start", "end")
    res = await wf.invoke(inputs={"msg": "hello"}, session=create_workflow_session(session_id="repro-1"))
    print(res.result)  # Actual: {'output': {'msg': ''}}

asyncio.run(main())
```

### Expected Behavior
Either:
1. When `Start()` is registered without `inputs_schema`, pass through all top-level keys from `wf.invoke(inputs=...)` automatically (zero-boilerplate default), OR
2. Emit an explicit warning / `ValueError` during graph validation if downstream nodes reference `${start.<key>}` that is not declared in `Start`'s `inputs_schema`.

### Workaround Confirmed
Explicitly passing `inputs_schema={"msg": "${msg}"}` to `wf.set_start_comp("start", Start(), inputs_schema=...)` resolves the issue.
```

---

## Issue 2（安全与健壮性增强）：`ReActAgentConfig.configure_model_client()` 默认 `verify_ssl=False` 且缺少 `timeout` / `max_retries` 参数

**建议标题**：
`[Enhancement] ReActAgentConfig.configure_model_client() defaults verify_ssl=False and lacks configurable timeout / max_retries`

**正文（直接复制粘贴）：**

```markdown
### Environment
- `openjiuwen`: `0.1.21`
- Python: `3.12`

### Problem
Inspecting `ReActAgentConfig.configure_model_client` in `openjiuwen 0.1.21` shows:
```python
(self, provider: str, api_key: str, api_base: str, model_name: str, verify_ssl: bool = False) -> ReActAgentConfig
```

Two practical issues arise when deploying `ReActAgent` into real-time physical-world / IoT services (such as our home-safety guardian agent):
1. **Default `verify_ssl=False`**: Disabling TLS certificate verification by default introduces unnecessary MITM risk when calling public HTTPS model endpoints (e.g., DashScope / OpenAI-compatible APIs). Defaulting `verify_ssl=True` with explicit opt-out for local self-signed gateways is safer.
2. **No per-agent `timeout` / `max_retries` control**: In latency-sensitive scenarios (voice response, safety alerts), callers need a tight request timeout (e.g., `timeout=8.0, max_retries=1`) so the application can fail over cleanly to a deterministic fallback instead of stalling.

### Proposed Improvement
Extend `configure_model_client(...)` with backwards-compatible optional parameters:
- `verify_ssl: bool = True` (or clearly documented deprecation transition)
- `timeout: float = 30.0`
- `max_retries: int = 2`

Happy to submit a PR if maintainers agree with this direction!
```

---

## Issue 3（性能优化）：仅导入 `openjiuwen.core.workflow` 时立即初始化全部重型文档/向量解析器，冷启动耗时偏长

**建议标题**：
`[Perf] Importing openjiuwen.core.workflow eagerly registers heavy parsers and vector stores (Milvus/Chroma/PDF/Word/Excel), increasing cold-start time on edge/2GB servers`

**正文（直接复制粘贴）：**

```markdown
### Environment
- `openjiuwen`: `0.1.21`
- Python: `3.12.16`
- Host: 2 vCPU / 2 GiB RAM Ubuntu 22.04 ECS (and Windows 11 laptop)

### Observation
Even when an application only imports `openjiuwen.core.workflow` (without using RAG, retrieval, or document parsing), importing the package eagerly initializes connector pools, Milvus/Chroma query expression support, and all file parsers (`ExcelParser`, `PDFParser`, `WordParser`, `ImageParser`), logging ~18 registration lines and adding ~5–6 seconds of cold-start latency and extra baseline memory footprint:

```text
INFO | Registered connector pool type: default
INFO | Registered connector pool type: httpx
INFO | Registered query expression support for milvus
INFO | Registered query expression support for chroma
INFO | Registered parser ExcelParser for .xlsx
...
INFO | Registered parser PDFParser for .pdf
INFO | Registered parser WordParser for .docx
```

### Impact
For lightweight IoT / edge-device agents (e.g., 2GB RAM cloud instances or Raspberry Pi gateways running `openjiuwen` workflows), lazy loading retrieval & document parsers on first use would noticeably cut startup time and RAM consumption.

### Proposal
Defer registration of optional retrieval backends (`milvus`, `chroma`) and document parsers (`pdf`, `docx`, `xlsx`, `image`) until `openjiuwen.core.retrieval` or parser modules are explicitly imported or invoked.
```
