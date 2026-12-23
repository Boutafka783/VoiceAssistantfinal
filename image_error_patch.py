# Shows the server's real reason when image generation/edit gets HTTP 503. Run after all other patches.
P = "app/src/main/java/com/zevorix/assistant/data/AiChatService.kt"
s = open(P, encoding="utf-8").read()
old = "503 -> ImageResult.Error(AiError.NOT_CONFIGURED)"
new = '503 -> ImageResult.Error(AiError.OTHER, "HTTP 503 ${raw.take(160)}")'
if old in s:
    open(P, "w", encoding="utf-8").write(s.replace(old, new))
    print(">> image 503 detail applied")
elif new in s:
    print(">> image 503 detail already applied")
else:
    raise SystemExit("image_error_patch: 503 branch not found")
