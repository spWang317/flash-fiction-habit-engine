"""본문 제공 범위.

운영 설정 `reading_mode` 하나와 작품의 `licensed` 표시로, 작품마다 본문을
어디까지 내보낼지 정한다. 계약이 늘어나는 동안 코드 배포 없이 범위를 넓힌다.

| reading_mode  | 이용 허락 작품 | 그 밖의 작품 |
|---------------|----------------|--------------|
| metadata_only | 서지·요약만    | 서지·요약만  |
| preview       | 도입부         | 도입부       |
| licensed      | 전문           | 서지·요약만  |
| open          | 전문           | 전문         |
"""
from typing import Literal

Access = Literal["none", "preview", "full"]
READING_MODES = ("metadata_only", "preview", "licensed", "open")

_SENTENCE_ENDS = (".", "!", "?", "…", "”", "\n")


def decide_access(reading_mode: str, licensed: bool, has_body: bool) -> Access:
    if not has_body:
        return "none"
    if reading_mode == "open" or (reading_mode == "licensed" and licensed):
        return "full"
    if reading_mode == "preview":
        return "preview"
    return "none"


def preview_slice(text: str, max_chars: int, max_ratio: float) -> str:
    """도입부만 잘라 낸다. 가능하면 문장이 끝나는 곳에서 자른다.

    도입부는 본문의 앞부분 그대로이고 따로 저장하지 않는다.
    """
    limit = min(max_chars, int(len(text) * max_ratio))
    if limit <= 0:
        return ""
    head = text[:limit]
    cut = max(head.rfind(ch) for ch in _SENTENCE_ENDS)
    if cut >= limit // 2:
        return head[: cut + 1].rstrip()
    return head
