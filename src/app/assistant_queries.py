"""Conservative, deterministic routing for product help versus source evidence.

Help describes implemented local workflows. It does not query files, a model,
network state or a validation receipt. Ambiguous medical questions stay on the
source-evidence path; this module never interprets clinical findings.
"""
from __future__ import annotations

from copy import deepcopy
import re


_HELP = {
    "more_data": {
        "title": "Adding more local evidence",
        "message": "A larger collection needs new, separately versioned local input and prediction files. Beagle does not currently import new files through the workspace.",
        "steps": [
            "Prepare input JSONL in the existing input schema. Validate unique material IDs, source-text hashes and metadata; check duplicates and product, date and source coverage.",
            "Run the existing local pipeline for those inputs and save matching prediction JSONL as a new artifact. Keep the previous input and prediction files unchanged.",
            "Open the workspace with --items <new-input.jsonl> --predictions <matching-predictions.jsonl>, then inspect Method & quality before building a new brief.",
        ],
        "limits": [
            "There is no drag-and-drop uploader or arbitrary PDF/CSV ingestion in the current interface.",
            "More data can add duplicates, conflicting claims or missing context; it does not guarantee better evidence or model accuracy.",
            "No tested maximum dataset capacity is established. Benchmark the larger workload before relying on it.",
        ],
        "documentation": ["docs/UI.md", "README.md", "data/official/README.md"],
    },
    "import": {
        "title": "Supported local input format",
        "message": "The workspace reads local input JSONL and matching pipeline prediction JSONL through --items and --predictions. It has no file-upload panel or general PDF/CSV converter.",
        "steps": [
            "Prepare any new source material outside the workspace in the existing input schema, preserving source identity, dates, exact text and its hash. A PDF or CSV cannot simply be renamed to JSONL.",
            "Validate schema, unique IDs and source hashes, check duplication and scope, then use the existing local pipeline to create matching prediction JSONL.",
            "Use a new versioned input/prediction pair when opening the workspace. Inspect quotation matching and coverage before creating a brief; retain the earlier artifacts.",
        ],
        "limits": [
            "This answer does not import, convert or analyze a file.",
            "Arbitrary PDF, CSV and other document ingestion is not implemented in the current app.",
            "A valid file format or exact quotation does not establish clinical accuracy or applicability.",
        ],
        "documentation": ["docs/UI.md", "README.md", "data/official/README.md"],
    },
    "capacity": {
        "title": "Capacity needs a local workload check",
        "message": "Beagle has no established maximum dataset capacity for arbitrary larger collections. More files also require new validated inputs and matching pipeline predictions.",
        "steps": [
            "Test a representative, separately versioned collection on the actual machine. Record loading time, inference time and memory use rather than assuming a size limit.",
            "Check schema, IDs, source hashes, duplicates, quotation validity and evidence coverage before expanding the collection further.",
            "Use product, date, source and speaker filters to keep review focused; review low sample sizes and gaps before interpreting a larger trend.",
        ],
        "limits": [
            "No tested maximum size or performance guarantee is stated by this help answer.",
            "More material does not guarantee stronger evidence, more independent events or better model accuracy.",
            "The UI reads prepared artifacts; it does not automatically run inference on added files.",
        ],
        "documentation": ["docs/UI.md", "README.md"],
    },
    "offline": {
        "title": "Local model and offline verification",
        "message": "Local files, a localhost page and a successful local model request do not prove network isolation. Treat offline acceptance as unverified unless a matching human-isolated run and its recorded checks support it.",
        "steps": [
            "Inspect Method & quality for the actual model/run record, current-build receipt and recorded validation time. Check local model reports endpoint health, not offline acceptance.",
            "Inspect matching evidence is deterministic and does not request inference. Run local 3B evidence check explicitly requests the optional local extract selector.",
            "For offline acceptance, follow docs/OFFLINE_DEMO.md: a human isolates external network access while keeping loopback, runs the prepared checks and inspects the saved receipt, then restores connectivity manually.",
        ],
        "limits": [
            "This product-help answer does not probe a model, inspect network state or verify a receipt.",
            "An online rehearsal is not a network-off acceptance result.",
            "Local extract selection does not validate speaker attribution, clinical conclusions or briefing applicability.",
        ],
        "documentation": ["docs/OFFLINE_DEMO.md", "docs/UI.md"],
    },
    "capabilities": {
        "title": "What Beagle can help you do",
        "message": "Beagle helps a Medical Affairs analyst prepare a reviewable launch brief: find a candidate signal, inspect who expressed it, follow its quotations to local source text and record human review.",
        "steps": [
            "Choose a briefing task or browse all signals, set the scope and inspect evidence coverage and speaker trends.",
            "Follow the evidence trail to exact quotations, source provenance and the saved review record. Ask Beagle about the selected evidence or challenge a judgment.",
            "Record objections, applicability checks and review decisions locally; preview and export a Markdown or print-ready HTML brief with citations and open questions.",
        ],
        "limits": [
            "Deterministic evidence inspection and optional local 3B extract selection are separate operations; neither supplies missing original model reasoning.",
            "The assistant is bounded to local evidence and cannot provide patient-specific treatment or dosing advice.",
            "Local roles are unauthenticated. Beagle does not automatically approve a medical conclusion, send email or import arbitrary documents.",
        ],
        "documentation": ["docs/UI.md", "docs/BRAND.md", "docs/MEDICAL_STORY.md"],
    },
}

_MEDICAL = re.compile(
    r"\b(?:tagrisso|rybrevant|lazcluze|osimertinib|amivantamab|lazertinib|egfr|nsclc|paloma(?:-?3)?|mariposa|"
    r"survival|efficacy|safety|convenience|evidence[ _]quality|access[ _]cost|toxicity|adverse|clinical|trials?|patients?|physicians?|doctors?|payers?|treatment|dosing|dose|infusion|injection|vte|rash|regulator|hcp)\b"
    r"|tagrisso|rybrevant|lazcluze|osimertinib|amivantamab|lazertinib|egfr|nsclc"
    r"|肺癌|患者|病人|医生|支付方|临床|试验|生存|疗效|安全性|便利性|可及性|证据质量|不良反应|给药|剂量|治疗|奥希替尼|阿米万妥|雷泽替尼"
)
_EVIDENCE_REQUEST = re.compile(
    r"\b(?:what|which|why|does?|did|is|are|can|could)\b.{0,100}\b(?:show|mean|support|prove|suggest|demonstrate|"
    r"contradict|compare|improve|labeled|labelled|classified|scored|assigned)\b"
    r"|\bwhy\b.{0,100}\b(?:safety|score|speaker|label|classification)\b"
    r"|说明了什么|表明什么|证明|支持.{0,20}(?:结论|判断|疗效)|为什么.{0,40}(?:判|归因|评分|分数|标签)|有哪些.{0,12}(?:证据|反证)"
)
_OPERATIONS = re.compile(
    r"\b(?:import|upload|ingest|load|add|append|attach|read|convert|support)\b.{0,90}\b(?:data|datasets?|files?|pdfs?|csvs?|jsonl|records?|documents?)\b"
    r"|\b(?:pdfs?|csvs?|jsonl|files?|datasets?)\b.{0,60}\b(?:import|upload|ingestion|conversion|supported)\b"
    r"|drag[ -]?(?:and[ -]?)?drop|导入|上传|拖拽|拖放|加载.{0,20}(?:数据|文件|材料)|(?:添加|追加|接入|读入|转换).{0,20}(?:数据|文件|材料|资料|文献|pdf|csv|jsonl)"
)
_MORE = re.compile(
    r"\b(?:what if|if|suppose)\b.{0,60}\b(?:more|additional|extra|larger|bigger)\s+(?:data(?:set| set)?|collections?|files?|materials?|evidence|records?|documents?)\b"
    r"|\b(?:have|add|bring|handle|use|include)\b.{0,35}\b(?:more|additional|extra|larger|bigger)\s+(?:data(?:set| set)?|collections?|files?|materials?|evidence|records?|documents?)\b"
    r"|(?:如果|假如|我有|还有).{0,12}(?:更多|额外|新增|大量).{0,12}(?:数据|材料|资料|文件|文献)"
    r"|(?:如果|假如|我有|还有|增加|添加|追加|更多).{0,25}(?:更多|额外|新增|更多的)?(?:数据|材料|资料|文件|文献).{0,25}(?:怎么办|怎么处理|如何|能|可以|吗|呢|？|\?)"
)
_CAPACITY = re.compile(
    r"\b(?:capacity|scaling|scale|scalability|maximum|limit|limits)\b.{0,70}\b(?:data|dataset|files?|records?|beagle|size|capacity)\b"
    r"|\b(?:data|dataset|beagle|file|record)\w*\b.{0,60}\b(?:capacity|scalability|maximum|size limit|scale)\b"
    r"|\bhow\s+(?:much|many|large|big)\b.{0,70}\b(?:data|files?|records?|dataset|beagle|memory)\b"
    r"|\b(?:can|does)\s+beagle\b.{0,45}\bhandle\b.{0,30}\b(?:records?|files?|data|million|thousand)\b"
    r"|(?:数据|文件|材料|记录).{0,20}(?:容量|上限|扩展|规模|变慢)|(?:最多|最大|多少).{0,20}(?:数据|文件|记录|容量)|能处理.{0,12}(?:多少|百万|万条)|最大上下文|(?:扩展|承载|支持).{0,20}(?:万条|百万|十万)"
)
_OFFLINE = re.compile(
    r"\b(?:offline|network isolation|network-off|internet connection|local model status)\b"
    r"|\b(?:network|connectivity)\s+(?:status|state)\b|\b(?:local|localhost)\s+(?:3b\s+)?model\b"
    r"|\b(?:is|check|verify)\b.{0,35}\blocal\s+(?:3b\s+)?model\b.{0,30}\b(?:running|ready|available|status)\b"
    r"|断网|离线|联网|本地模型|本地模型.{0,15}(?:状态|运行|启动|可用)|(?:查看|检查|验证).{0,15}(?:网络|模型状态)"
)
_CAPABILITIES = re.compile(
    r"\bwhat\s+(?:can|does)\s+(?:beagle|you|this (?:app|workspace|tool))\s+do\b"
    r"|\b(?:beagle|this app|this workspace)\b.{0,20}\b(?:capabilities|features|help me)\b"
    r"|\bhow\s+(?:do i|to)\s+use\s+(?:beagle|this (?:app|workspace|tool))\b"
    r"|(?:beagle|你|这个(?:应用|工作台|工具|项目)).{0,12}(?:能做什么|可以做什么|有什么功能|能帮我做什么|能帮我什么)"
    r"|(?:怎么|如何)使用\s*beagle|beagle\s*的功能"
)


def route_question(question: str) -> dict:
    """Return static product help only for recognizable workflow questions.

    Medical-content requests win over vague product terms. A clear file-import
    request can mention a product or clinical source while still asking about
    supported formats. Anything else remains an evidence question. Returned
    lists are detached so one caller cannot change a later help response.
    """
    if not isinstance(question, str):
        raise TypeError("question must be text")
    text = re.sub(r"\s+", " ", question.casefold()).strip()
    if not text:
        return {"kind": "evidence"}
    operation = bool(_OPERATIONS.search(text))
    medical = bool(_MEDICAL.search(text))
    if medical and (not operation or _EVIDENCE_REQUEST.search(text)):
        return {"kind": "evidence"}
    if operation:
        topic = "import"
    elif _MORE.search(text):
        topic = "more_data"
    elif _CAPACITY.search(text):
        topic = "capacity"
    elif _OFFLINE.search(text):
        topic = "offline"
    elif _CAPABILITIES.search(text):
        topic = "capabilities"
    else:
        return {"kind": "evidence"}
    return {"kind": "capability", "topic": topic, **deepcopy(_HELP[topic])}
