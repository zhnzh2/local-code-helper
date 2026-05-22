from openai import OpenAI, APIError, APIConnectionError, RateLimitError, BadRequestError

from config import (
    OPENROUTER_API_KEY,
    OPENROUTER_MODEL,
    APP_NAME,
    APP_URL,
    normalize_model_id,
)

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=OPENROUTER_API_KEY,
)

def format_openrouter_error(exc: Exception) -> str:
    if isinstance(exc, RateLimitError):
        return f"OpenRouter 速率限制或上游模型繁忙：{exc}"

    if isinstance(exc, BadRequestError):
        return f"OpenRouter 请求参数错误，可能是当前模型不支持此类请求：{exc}"

    if isinstance(exc, APIConnectionError):
        return f"无法连接 OpenRouter，请检查网络、代理或 OpenRouter 状态：{exc}"

    if isinstance(exc, APIError):
        return f"OpenRouter API 错误：{exc}"

    return f"模型调用失败：{exc}"

def ask_code_assistant(
    system_prompt: str,
    user_prompt: str,
    model: str | None = None,
) -> str:
    selected_model = normalize_model_id(model)

    response = client.chat.completions.create(
        model=selected_model,
        messages=[
            {
                "role": "system",
                "content": system_prompt,
            },
            {
                "role": "user",
                "content": user_prompt,
            },
        ],
        extra_headers={
            "HTTP-Referer": APP_URL,
            "X-OpenRouter-Title": APP_NAME,
        },
        temperature=0.2,
    )

    message = response.choices[0].message

    if message.content is None:
        return "[模型没有返回文本内容]"

    return message.content

def ask_ai_with_messages(
    system_prompt: str,
    messages: list[dict],
    model: str | None = None,
) -> str:
    """
    支持多轮上下文的对话调用。

    注意：当前项目使用 OpenRouter，所以这里必须走 chat.completions，
    不要使用 OpenAI Responses API。
    """
    safe_messages: list[dict] = [
        {
            "role": "system",
            "content": system_prompt,
        }
    ]

    for item in messages:
        if not isinstance(item, dict):
            continue

        role = item.get("role")
        content = item.get("content")

        if role not in {"user", "assistant"}:
            continue

        if not isinstance(content, str) or not content.strip():
            continue

        safe_messages.append({
            "role": role,
            "content": content.strip(),
        })

    selected_model = normalize_model_id(model)

    try:
        response = client.chat.completions.create(
            model=selected_model,
            messages=safe_messages,
            extra_headers={
                "HTTP-Referer": APP_URL,
                "X-OpenRouter-Title": APP_NAME,
            },
            temperature=0.2,
        )
    except Exception as exc:
        raise RuntimeError(format_openrouter_error(exc)) from exc

    message = response.choices[0].message

    if message.content is None:
        return "[模型没有返回文本内容]"

    return message.content