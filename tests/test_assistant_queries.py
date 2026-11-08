"""Static product help must not capture a clinical-evidence question."""
from pathlib import Path

import pytest

from app.assistant_queries import route_question

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("question,topic", [
    ("What if I have more data?", "more_data"),
    ("  WHAT IF I HAVE MORE DATA?  ", "more_data"),
    ("I have additional documents", "more_data"),
    ("What if I have a larger dataset?", "more_data"),
    ("如果我有更多数据怎么办？", "more_data"),
    ("如果有更多数据呢", "more_data"),
    ("我有更多材料", "more_data"),
    ("更多数据怎么处理？", "more_data"),
    ("How do I import more files?", "import"),
    ("Can I upload PDFs?", "import"),
    ("Does Beagle support CSV files?", "import"),
    ("Can I drag and drop my files?", "import"),
    ("How do I upload a larger safety dataset?", "import"),
    ("How do I import Tagrisso clinical trial PDFs?", "import"),
    ("如何导入更多安全性数据？", "import"),
    ("如何导入更多Tagrisso数据？", "import"),
    ("可以上传更多临床试验文件吗？", "import"),
    ("我想导入 CSV 文件", "import"),
    ("如何添加新的 JSONL 数据？", "import"),
    ("How much data can Beagle handle?", "capacity"),
    ("What is the maximum dataset size?", "capacity"),
    ("Does Beagle scale?", "capacity"),
    ("Can Beagle handle a million records?", "capacity"),
    ("最多支持多少条数据？", "capacity"),
    ("数据规模增加会变慢吗？", "capacity"),
    ("可以扩展到十万条数据吗？", "capacity"),
    ("Is Beagle offline?", "offline"),
    ("How do I check network isolation?", "offline"),
    ("Is the local 3B model running?", "offline"),
    ("What does Check local model do?", "offline"),
    ("怎么证明断网运行？", "offline"),
    ("本地模型启动了吗？", "offline"),
    ("这个工具是否联网？", "offline"),
    ("What can Beagle do?", "capabilities"),
    ("What can you do?", "capabilities"),
    ("How do I use this workspace?", "capabilities"),
    ("Beagle 有什么功能？", "capabilities"),
    ("你能帮我做什么？", "capabilities"),
    ("如何使用 Beagle？", "capabilities"),
])
def test_recognizable_english_and_chinese_workflow_questions_are_product_help(question, topic):
    result = route_question(question)
    assert result["kind"] == "capability"
    assert result["topic"] == topic
    assert all(isinstance(result[field], str) and result[field] for field in ("title", "message"))
    for field in ("steps", "limits", "documentation"):
        assert isinstance(result[field], list) and result[field]
        assert all(isinstance(value, str) and value for value in result[field])
    assert all(not Path(path).is_absolute() and (ROOT / path).is_file() for path in result["documentation"])


@pytest.mark.parametrize("question", [
    "More survival data for Tagrisso",
    "What if I have more data about convenience?",
    "What if I have more data from trials?",
    "What if I have more evidence from physicians?",
    "What if I have more data on evidence quality?",
    "What do the clinical trial data show?",
    "Why was this labeled safety?",
    "Do more trial data support Tagrisso survival?",
    "Can more data prove the Rybrevant survival claim?",
    "What do the uploaded clinical trial data show?",
    "Why was the PDF quotation classified as safety?",
    "What did the local model find about Tagrisso safety?",
    "Which offline trial data support this treatment?",
    "Is this CSV evidence enough to support amivantamab efficacy?",
    "Could the evidence suggest a lower dose?",
    "What does this regulator statement mean?",
    "What can more Tagrisso safety data tell us?",
    "Why was this speaker assigned as HCP?",
    "Which sources contradict the convenience claim?",
    "更多 Tagrisso 生存数据说明了什么？",
    "更多Tagrisso数据怎么办？",
    "更多试验数据支持生存获益吗？",
    "导入的临床试验数据说明了什么？",
    "为什么这条数据被判为安全性？",
    "更多肺癌材料可以证明疗效更好吗？",
    "本地模型找到了什么安全性证据？",
    "这些患者数据能说明什么？",
    "能增加奥希替尼的剂量吗？",
    "What changed this week?",
    "Tell me about the selected quotation",
    "More evidence",
    "CSV",
    "Hello",
    "",
    "   ",
])
def test_medical_content_and_ambiguous_questions_remain_evidence(question):
    assert route_question(question) == {"kind": "evidence"}


def test_import_help_preserves_the_actual_file_and_versioning_boundaries():
    help = route_question("Can I import a CSV?")
    text = " ".join([help["message"], *help["steps"], *help["limits"]])
    assert "--items" in text and "--predictions" in text and "JSONL" in text
    assert "no file-upload panel" in text
    assert "hash" in text and "unique IDs" in text and "new versioned" in text
    assert "does not import, convert or analyze a file" in text


def test_capacity_and_offline_help_do_not_invent_acceptance_or_accuracy():
    capacity = route_question("What is Beagle's dataset capacity?")
    assert capacity["topic"] == "capacity"
    assert "no established maximum" in capacity["message"]
    assert any("does not guarantee" in limit for limit in capacity["limits"])
    offline = route_question("Is the model offline?")
    text = " ".join([offline["message"], *offline["steps"], *offline["limits"]])
    assert "unverified unless" in text
    assert "a human isolates" in text and "loopback" in text
    assert "does not probe" in text
    assert "deterministic" in text and "explicitly requests" in text


def test_returned_payloads_are_independent_and_need_no_runtime_access(monkeypatch):
    # A pure help lookup must remain usable while files/model/network are unavailable.
    monkeypatch.setattr(Path, "read_text", lambda *_a, **_k: pytest.fail("Help must not read runtime files"))
    first = route_question("What can Beagle do?")
    first["steps"].clear()
    first["limits"][0] = "Changed by caller"
    first["documentation"].append("not-a-real-path")
    second = route_question("What can Beagle do?")
    assert second["steps"] and "Changed by caller" not in second["limits"]
    assert "not-a-real-path" not in second["documentation"]


@pytest.mark.parametrize("value", [None, 42, [], {}])
def test_non_text_input_is_not_silently_classified(value):
    with pytest.raises(TypeError, match="question must be text"):
        route_question(value)
