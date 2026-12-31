#!/usr/bin/env python3
# ZV-AGENT-GUARD V1: run after agent_lock_patch.py (last source patch). Safe to run twice.
# - tap_point and unnamed elements: touch only (their label is chosen by the model, or unknown)
# - "confirm / تأكيد / إتمام" count as payment-like: touch only
# - without the overlay permission, say that the app must be opened, not only unlocked
P = "app/src/main/java/com/zevorix/assistant/service/"
CONTROL, APPROVAL, TASK = P + "ZvControlService.kt", P + "ZvApproval.kt", P + "AgentTaskService.kt"
MARK = "ZV-AGENT-GUARD V1"
files = {}


def load(p):
    if p not in files:
        with open(p, encoding="utf-8") as f:
            files[p] = f.read()
    return files[p]


def swap(p, old, new):
    s = load(p)
    if s.count(old) != 1:
        raise SystemExit("%s: %s: anchor found %d times: %r" % (MARK, p, s.count(old), old[:80]))
    files[p] = s.replace(old, new)


if MARK in load(CONTROL):
    print(">> %s already applied" % MARK)
    raise SystemExit(0)

swap(CONTROL, "    private fun confirm(question: String, done: (String) -> Unit, action: () -> Boolean) {\n",
     "    // " + MARK + "\n"
     "    private fun confirm(question: String, done: (String) -> Unit,\n"
     "                        touchOnly: Boolean = ZvApproval.isSensitive(question), action: () -> Boolean) {\n")
swap(CONTROL, "ZvApproval.begin(this, question) { ok ->", "ZvApproval.begin(this, question, touchOnly) { ok ->")
# tap_point: always touch
swap(CONTROL, '"Tap inside the red circle ($label)?"), finish) {',
     '"Tap inside the red circle ($label)?"), finish, touchOnly = true) {')
# tap on an element with no name: touch
swap(CONTROL, 't("الضغط على «$label»؟", "Tap \\"$label\\"?"), done) {',
     't("الضغط على «$label»؟", "Tap \\"$label\\"?"), done,\n'
     '                    touchOnly = label.isBlank() || ZvApproval.isSensitive(label)) {')

swap(APPROVAL, '"دفع|شراء|', '"تأكيد|تاكيد|أكد|إتمام|اتمام|\\\\bconfirm|دفع|شراء|')

swap(TASK, '''            ZvApproval.announce(context, if (Locale.getDefault().language == "en")
                "This step needs the screen. Unlock the phone to continue." else
                "هذه الخطوة تحتاج الشاشة. افتح قفل الهاتف لأكمل.")''',
     '''            val en = Locale.getDefault().language == "en"
            ZvApproval.announce(context, if (Settings.canDrawOverlays(context)) {
                if (en) "This step needs the screen. Unlock the phone to continue." else
                    "هذه الخطوة تحتاج الشاشة. افتح قفل الهاتف لأكمل."
            } else {
                if (en) "This step needs the screen. Unlock the phone and open Zevorix." else
                    "هذه الخطوة تحتاج الشاشة. افتح قفل الهاتف ثم افتح Zevorix."
            })''')

# write only after every anchor matched
for p, s in files.items():
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)
print(">> %s applied" % MARK)
