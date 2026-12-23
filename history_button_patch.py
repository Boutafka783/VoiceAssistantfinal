#!/usr/bin/env python3
"""زر «المحادثات السابقة» في القائمة الجانبية: ينقل البحث وقائمة المحادثات إلى نافذة كاملة."""
import pathlib, sys

files = list(pathlib.Path('.').glob('app/src/main/java/**/ui/MainScreen.kt'))
if not files:
    sys.exit('history_button_patch: MainScreen.kt not found')
path = files[0]
src = path.read_text(encoding='utf-8')
MARK = '// ZV-HISTORY-BUTTON'
if MARK in src:
    print('history_button_patch: already applied'); sys.exit(0)

def find(text, needle, start=0):
    i = text.find(needle, start)
    if i < 0:
        sys.exit('history_button_patch: anchor not found: ' + needle.strip())
    return i

begin = find(src, 'private fun SessionsDrawerContent(')
end = src.find('private fun AccessibilityBanner(', begin)
end = len(src) if end < 0 else end
fn = src[begin:end]

# 1) حالة النافذة + تمرير القائمة الجانبية
col = 'Column(modifier = Modifier.fillMaxSize()) {'
i = find(fn, 'ModalDrawerSheet {')
j = find(fn, col, i)
fn = (fn[:i] + MARK + '\n    val showHistory = remember { androidx.compose.runtime.mutableStateOf(false) }\n    '
      + fn[i:j] + 'Column(modifier = Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {'
      + fn[j + len(col):])

# 2) قص البحث والقائمة (من حقل البحث حتى نهاية when)
a = fn.rfind('\n', 0, find(fn, 'OutlinedTextField(')) + 1
k = find(fn, '{', find(fn, 'when {', a))
depth = 0
while True:
    depth += {'{': 1, '}': -1}.get(fn[k], 0)
    k += 1
    if depth == 0:
        break
block = fn[a:k]
block = block.replace('.clickable { onOpen(session.id) }',
                      '.clickable { showHistory.value = false; onOpen(session.id) }')

# 3) الزر والنافذة مكان الكتلة القديمة
dialog = '''            if (showHistory.value) {
                androidx.compose.ui.window.Dialog(
                    onDismissRequest = { showHistory.value = false },
                    properties = androidx.compose.ui.window.DialogProperties(usePlatformDefaultWidth = false)
                ) {
                    androidx.compose.material3.Surface(modifier = Modifier.fillMaxSize()) {
                        Column(modifier = Modifier.fillMaxSize().padding(top = 8.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Text(
                                    text = language.tr("المحادثات السابقة", "Previous chats"),
                                    style = MaterialTheme.typography.titleLarge,
                                    modifier = Modifier.weight(1f).padding(horizontal = 16.dp)
                                )
                                IconButton(onClick = { showHistory.value = false }) {
                                    Icon(imageVector = Icons.Filled.Close, contentDescription = language.tr("إغلاق", "Close"))
                                }
                            }
''' + block + '''
                        }
                    }
                }
            }'''
fn = fn[:a] + dialog + fn[k:]

button = '''androidx.compose.material3.OutlinedButton(
                onClick = { showHistory.value = true },
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(start = 16.dp, end = 16.dp, bottom = 12.dp)
            ) {
                Text(language.tr("المحادثات السابقة", "Previous chats") + " (${sessions.size})")
            }

            '''
s = find(fn, 'androidx.compose.material3.OutlinedButton(')   # زر النماذج
fn = fn[:s] + button + fn[s:]

src = src[:begin] + fn + src[end:]
for imp in ('androidx.compose.foundation.rememberScrollState', 'androidx.compose.foundation.verticalScroll'):
    if 'import ' + imp + '\n' not in src:
        src = src.replace('\nimport ', '\nimport ' + imp + '\nimport ', 1)
path.write_text(src, encoding='utf-8')
print('history_button_patch: OK ->', path)
