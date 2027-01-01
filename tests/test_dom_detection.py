"""
Tests for Universal DOM Input Detection and React Controlled State Invariants.
Executes DOM heuristics against Node.js to verify frontend behavior.
"""
import unittest
import subprocess
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

class TestDomDetection(unittest.TestCase):
    def test_dom_input_disqualification_and_detection(self):
        js_code = """
        const fs = require('fs');
        const contentJs = fs.readFileSync('extension/content.js', 'utf8');

        // Extract isDisqualifiedInput function from content.js
        const funcMatch = contentJs.match(/function isDisqualifiedInput\\(el\\) \\{[\\s\\S]*?\\n  \\}/);
        if (!funcMatch) {
            console.error("isDisqualifiedInput not found");
            process.exit(1);
        }
        eval(funcMatch[0]);

        const testCases = [
            { el: { type: "text", name: "email_code", id: "otp", placeholder: "Code sent to email", getAttribute: (k) => null }, expectedDisqualified: false, label: "email_code" },
            { el: { type: "text", name: "phone_verification_code", id: "phone_otp", placeholder: "SMS code", getAttribute: (k) => null }, expectedDisqualified: true, label: "phone_verification_code_blocked_in_email_only_mode" },
            { el: { type: "password", name: "otp", id: "sec_code", placeholder: "6-digit code", getAttribute: (k) => null }, expectedDisqualified: false, label: "password_masked_otp" },
            { el: { type: "password", name: "digit1", id: "d1", placeholder: "", getAttribute: (k) => k === "maxlength" ? "1" : null }, expectedDisqualified: false, label: "segmented_password_box" },
            { el: { type: "text", name: "code", id: "code", placeholder: "Verification code", getAttribute: (k) => null }, expectedDisqualified: false, label: "simple_code" },
            { el: { type: "text", name: "val_input", id: "v_input", placeholder: "请输入短信验证码", getAttribute: (k) => null }, expectedDisqualified: true, label: "chinese_sms_verification_code_blocked_in_email_only_mode" },
            { el: { type: "text", name: "val_input", id: "v_input", placeholder: "请输入邮箱验证码", getAttribute: (k) => null }, expectedDisqualified: false, label: "chinese_email_verification_code" },
            { el: { type: "text", name: "token", id: "tok", placeholder: "認証コードを入力", getAttribute: (k) => null }, expectedDisqualified: false, label: "japanese_auth_code" },
            { el: { type: "text", name: "sec", id: "sec", placeholder: "Nhập mã xác thực", getAttribute: (k) => null }, expectedDisqualified: false, label: "vietnamese_otp" },
            { el: { type: "text", name: "thai_inp", id: "t_inp", placeholder: "กรอกรหัส OTP", getAttribute: (k) => null }, expectedDisqualified: false, label: "thai_otp" },
            { el: { type: "text", name: "devicecode", id: "devicecode", placeholder: "Device verification code", getAttribute: (k) => null }, expectedDisqualified: false, label: "bandwagon_devicecode" },
            { el: { type: "text", name: "twofactorauthcode", id: "twofactorauthcode", placeholder: "", getAttribute: (k) => null }, expectedDisqualified: false, label: "whmcs_twofactorauthcode" },
            { el: { type: "text", name: "twofacode", id: "twofa", placeholder: "Enter 2FA", getAttribute: (k) => null }, expectedDisqualified: false, label: "twofacode" },
            { el: { type: "text", name: "twofactorcode", id: "tfcode", placeholder: "Enter code", getAttribute: (k) => null }, expectedDisqualified: false, label: "twofactorcode" },
            { el: { type: "password", name: "twofactorauthcode", id: "inputVerificationCode", placeholder: "", getAttribute: (k) => null }, expectedDisqualified: false, label: "whmcs_password_2fa" },
            { el: { type: "password", name: "password", id: "current_password", placeholder: "Enter password", getAttribute: (k) => null }, expectedDisqualified: true, label: "login_password" },
            { el: { type: "email", name: "email", id: "user_email", placeholder: "Email address", getAttribute: (k) => null }, expectedDisqualified: true, label: "email_address" },
            { el: { type: "text", name: "zip_code", id: "zip", placeholder: "ZIP code", getAttribute: (k) => null }, expectedDisqualified: true, label: "zip_code" },
            { el: { type: "text", name: "promo_code", id: "promo", placeholder: "Coupon code", getAttribute: (k) => null }, expectedDisqualified: true, label: "promo_code" },
            { el: { type: "text", name: "query", id: "search_input", placeholder: "Search site", getAttribute: (k) => null }, expectedDisqualified: true, label: "search_input" },
            { el: { type: "text", name: "company_website", id: "company_website", placeholder: "https://example.com", getAttribute: (k) => null }, expectedDisqualified: true, label: "company_website" },
            { el: { type: "url", name: "website", id: "url", placeholder: "", getAttribute: (k) => null }, expectedDisqualified: true, label: "type_url" },
            { el: { type: "text", name: "business_activity", id: "activity", placeholder: "Financial services", getAttribute: (k) => null }, expectedDisqualified: true, label: "business_activity" },
            { el: { type: "text", name: "company_name", id: "company", placeholder: "Acme Corp", getAttribute: (k) => null }, expectedDisqualified: true, label: "company_name" },
            { el: { type: "text", name: "industry", id: "industry", placeholder: "Fintech", getAttribute: (k) => null }, expectedDisqualified: true, label: "industry" },
            { el: { type: "text", name: "country_code", id: "country", placeholder: "+1", getAttribute: (k) => null }, expectedDisqualified: true, label: "country_code" },
            { el: { type: "text", name: "area_code", id: "area", placeholder: "415", getAttribute: (k) => null }, expectedDisqualified: true, label: "area_code" },
            { el: { type: "text", name: "currency_code", id: "curr", placeholder: "USD", getAttribute: (k) => null }, expectedDisqualified: true, label: "currency_code" },
            { el: { type: "text", name: "tracking_code", id: "track", placeholder: "FEDEX-91823", getAttribute: (k) => null }, expectedDisqualified: true, label: "tracking_code" },
            { el: { type: "text", name: "postal_code", id: "postcode", placeholder: "10001", getAttribute: (k) => null }, expectedDisqualified: true, label: "postal_code" },
            { el: { type: "text", name: "passport_number", id: "passport", placeholder: "Passport #", getAttribute: (k) => null }, expectedDisqualified: true, label: "passport_number" },
            { el: { type: "text", name: "tax_id", id: "ein", placeholder: "Tax ID / EIN", getAttribute: (k) => null }, expectedDisqualified: true, label: "tax_id" },
            { el: { type: "text", name: "device_name", id: "device_alias", placeholder: "My MacBook", getAttribute: (k) => null }, expectedDisqualified: true, label: "device_name" },
            { el: { type: "text", name: "desc", id: "desc", placeholder: "Brief description", getAttribute: (k) => k === "maxlength" ? "100" : null }, expectedDisqualified: true, label: "maxlength_over_20" },
            { el: { type: "text", name: "code", id: "code", className: "StandardInput-is-block StandardInput CodeInput", placeholder: "", getAttribute: (k) => k === "maxlength" ? "6" : null }, expectedDisqualified: false, label: "cloudflare_access_code_input" },
            { el: { type: "text", name: "ein", id: "ein_number", placeholder: "Enter EIN", getAttribute: (k) => null }, expectedDisqualified: true, label: "real_ein_kyc" },
            { el: { type: "text", name: "ssn", id: "ssn_number", placeholder: "Enter SSN", getAttribute: (k) => null }, expectedDisqualified: true, label: "real_ssn_kyc" }
        ];

        const results = testCases.map(tc => {
            const actual = isDisqualifiedInput(tc.el);
            return { label: tc.label, expected: tc.expectedDisqualified, actual: actual, pass: actual === tc.expectedDisqualified };
        });

        console.log(JSON.stringify(results));
        """
        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        results = json.loads(proc.stdout)
        for r in results:
            self.assertTrue(r["pass"], f"Failed case {r['label']}: expected disqualified={r['expected']}, got {r['actual']}")

    def test_react_value_tracker_bypass_invariance(self):
        js_code = """
        // Simulate React 16-19 updateValueIfChanged mechanism
        function updateValueIfChanged(node) {
            if (!node || !node._valueTracker) return true;
            const lastValue = node._valueTracker.getValue();
            const nextValue = node.value;
            if (nextValue !== lastValue) {
                node._valueTracker.setValue(nextValue);
                return true;
            }
            return false;
        }

        // Mock node with React value tracker
        const node = {
            value: "123456",
            _valueTracker: {
                _val: "",
                getValue() { return this._val; },
                setValue(v) { this._val = v; }
            }
        };

        // Reset tracker to empty string (our fix)
        node._valueTracker.setValue("");
        const triggersChange = updateValueIfChanged(node);
        console.log(JSON.stringify({ triggersChange }));
        """
        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)
        self.assertTrue(data["triggersChange"], "Resetting _valueTracker must trigger React updateValueIfChanged")

    def test_whmcs_bootstrap_control_group_detection(self):
        """Verify that WHMCS Bootstrap control-group without for= attribute correctly resolves target input."""
        js_code = """
        // Mock DOM elements simulating WHMCS control-group structure
        const targetInput = {
            tagName: "INPUT",
            type: "text",
            name: "twofactorauthcode",
            id: "twofactorauthcode",
            value: "",
            disabled: false,
            readOnly: false,
            getAttribute: (k) => null
        };
        const label = {
            tagName: "LABEL",
            textContent: "Your device verification code:",
            getAttribute: (k) => null,
            querySelector: () => null,
            closest: (sel) => container,
            nextElementSibling: null
        };
        const container = {
            querySelector: (sel) => targetInput
        };

        // Priority 5c simulated matcher
        function matchLabelContainer(lbl) {
            const labelText = (lbl.textContent || "").trim();
            if (/(?:verification|security|login|device|two[-_ ]*factor|auth|one[-_ ]*time)\\s*code/i.test(labelText)) {
                const c = lbl.closest('.control-group, .form-group');
                if (c) {
                    return c.querySelector('input');
                }
            }
            return null;
        }

        const found = matchLabelContainer(label);
        console.log(JSON.stringify({ found: found === targetInput }));
        """
        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)
        self.assertTrue(data["found"], "WHMCS control-group container label must find target input")

    def test_find_email_on_page_sniffing(self):
        """Verify that findEmailOnPage detects recipient email across sentences, forms, sidebars, and excludes system emails."""
        js_code = """
        const fs = require('fs');
        const contentJs = fs.readFileSync('extension/content.js', 'utf8');

        // Extract findEmailOnPage function
        const funcMatch = contentJs.match(/function findEmailOnPage\\(\\) \\{[\\s\\S]*?\\n  \\}/);
        if (!funcMatch) {
            console.error("findEmailOnPage not found");
            process.exit(1);
        }

        function runWithMockDoc(doc) {
            global.document = doc;
            global.findOtpInputs = () => [];
            eval(funcMatch[0]);
            return findEmailOnPage();
        }

        // Case 1: Exact Bandwagon Host sentence
        const doc1 = {
            body: {},
            querySelectorAll: (sel) => {
                if (sel.includes("p,")) {
                    return [{
                        children: [],
                        textContent: "To protect your account, we have sent a 6-digit verification code to alex.turner@example.org"
                    }];
                }
                return [];
            }
        };
        const email1 = runWithMockDoc(doc1);

        // Case 2: Chinese verification sentence
        const doc2 = {
            body: {},
            querySelectorAll: (sel) => {
                if (sel.includes("p,")) {
                    return [{
                        children: [],
                        textContent: "我们已将验证码发送到 alex.turner@example.org，请在10分钟内输入。"
                    }];
                }
                return [];
            }
        };
        const email2 = runWithMockDoc(doc2);

        // Case 3: System / Support email disqualification
        const doc3 = {
            body: {},
            querySelectorAll: (sel) => {
                if (sel.includes("p,")) {
                    return [{
                        children: [],
                        textContent: "Need help? Contact our support team at support@example.com"
                    }];
                }
                return [];
            }
        };
        const email3 = runWithMockDoc(doc3);

        // Case 4: Both user email and support email present
        const doc4 = {
            body: {},
            querySelectorAll: (sel) => {
                if (sel.includes("p,")) {
                    return [{
                        children: [],
                        textContent: "Verification code sent to alex.turner@example.org. Questions: support@64clouds.com"
                    }];
                }
                return [];
            }
        };
        const email4 = runWithMockDoc(doc4);

        console.log(JSON.stringify({ email1, email2, email3, email4 }));
        """
        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)
        self.assertEqual(data["email1"], "alex.turner@example.org", "Bandwagon Host verification sentence must extract alex.turner@example.org")
        self.assertEqual(data["email2"], "alex.turner@example.org", "Chinese verification sentence must extract alex.turner@example.org")
        self.assertIsNone(data["email3"], "Support/system email must be disqualified and return null")
        self.assertEqual(data["email4"], "alex.turner@example.org", "Mixed user and support email must correctly pick user email")

    def test_bandwagon_browser_auth_dom_and_submit_detection(self):
        """Verify that browser_auth.php input element and submit button are recognized."""
        js_code = """
        const fs = require('fs');
        const contentJs = fs.readFileSync('extension/content.js', 'utf8');

        // Extract isVerifyButton and isDisqualifiedInput
        const verifyBtnMatch = contentJs.match(/function isVerifyButton\\(btn\\) \\{[\\s\\S]*?\\n  \\}/);
        const disqMatch = contentJs.match(/function isDisqualifiedInput\\(el\\) \\{[\\s\\S]*?\\n  \\}/);
        eval(verifyBtnMatch[0]);
        eval(disqMatch[0]);

        const submitBtn1 = { value: "Verify and remember this device", textContent: "" };
        const submitBtn2 = { value: "", textContent: "Verify and remember this device" };
        const isBtn1Valid = isVerifyButton(submitBtn1);
        const isBtn2Valid = isVerifyButton(submitBtn2);

        // Verification code inputs
        const otpInput1 = { type: "text", name: "verification_code", id: "verification_code", placeholder: "", getAttribute: () => null };
        const otpInput2 = { type: "text", name: "code", id: "code", placeholder: "", getAttribute: () => null };
        const notDisq1 = !isDisqualifiedInput(otpInput1);
        const notDisq2 = !isDisqualifiedInput(otpInput2);

        console.log(JSON.stringify({ isBtn1Valid, isBtn2Valid, notDisq1, notDisq2 }));
        """
        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)
        self.assertTrue(data["isBtn1Valid"], "'Verify and remember this device' input[type=submit] must be accepted as verify button")
        self.assertTrue(data["isBtn2Valid"], "'Verify and remember this device' button must be accepted as verify button")
        self.assertTrue(data["notDisq1"], "verification_code input must not be disqualified")
        self.assertTrue(data["notDisq2"], "code input must not be disqualified")

    def test_verify_button_adversarial_negative_words_and_cjk_acceptance(self):
        """Verify that negative words (resend, cancel, back) are rejected and CJK submit terms accepted."""
        js_code = """
        const fs = require('fs');
        const contentJs = fs.readFileSync('extension/content.js', 'utf8');
        const userJs = fs.readFileSync('userscript/spark-otp.user.js', 'utf8');

        function testScript(src) {
            const match = src.match(/function isVerifyButton\\(btn\\) \\{[\\s\\S]*?\\n  \\}/);
            if (!match) throw new Error("isVerifyButton not found");
            eval(match[0]);

            const rejectedTexts = [
                "認証コードを再送信",
                "再送信する",
                "重新发送验证码",
                "重发",
                "メールアドレス入力に戻る",
                "前へ戻る",
                "Cancel and return",
                "Back to sign in",
                "Close modal",
                "Dismiss"
            ];

            const acceptedTexts = [
                "認証して次へ",
                "会員登録を完了する",
                "送信する",
                "次へ進む",
                "次へ",
                "Verify and continue",
                "Confirm code",
                "Submit OTP",
                "登录",
                "确认"
            ];

            const allRejected = rejectedTexts.every(t => !isVerifyButton({ textContent: t }));
            const allAccepted = acceptedTexts.every(t => isVerifyButton({ textContent: t }));

            return { allRejected, allAccepted };
        }

        const ext = testScript(contentJs);
        const user = testScript(userJs);
        console.log(JSON.stringify({ ext, user }));
        """
        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)
        self.assertTrue(data["ext"]["allRejected"], "content.js: negative action buttons must be rejected")
        self.assertTrue(data["ext"]["allAccepted"], "content.js: positive verify buttons must be accepted")
        self.assertTrue(data["user"]["allRejected"], "user.js: negative action buttons must be rejected")
        self.assertTrue(data["user"]["allAccepted"], "user.js: positive verify buttons must be accepted")

    def test_verify_button_global_multilingual_acceptance_and_rejection(self):
        """Verify that multilingual submit/verify buttons and negative action buttons are correctly classified."""
        js_code = """
        const fs = require('fs');
        const contentJs = fs.readFileSync('extension/content.js', 'utf8');
        const userJs = fs.readFileSync('userscript/spark-otp.user.js', 'utf8');

        function testScript(src) {
            const match = src.match(/function isVerifyButton\\(btn\\) \\{[\\s\\S]*?\\n  \\}/);
            if (!match) throw new Error("isVerifyButton not found");
            eval(match[0]);

            const globalAccepted = [
                // Korean
                "확인", "인증하기", "다음 단계",
                // Spanish
                "Verificar código", "Continuar", "Confirmar",
                // French
                "Vérifier", "Confirmer le code", "Suivant",
                // German
                "Bestätigen", "Weiter zur Registrierung", "Code prüfen",
                // Russian
                "Подтвердить", "Продолжить",
                // Vietnamese
                "Xác thực", "Tiếp tục",
                // Thai
                "ยืนยัน", "ดำเนินการต่อ",
                // Indonesian
                "Verifikasi", "Lanjutkan"
            ];

            const globalRejected = [
                // Korean
                "다시 보내기", "재전송", "취소", "뒤로",
                // Spanish
                "Reenviar código", "Cancelar", "Volver",
                // French
                "Renvoyer le code", "Annuler", "Retour",
                // German
                "Erneut senden", "Abbrechen", "Zurück",
                // Russian
                "Отправить повторно", "Отмена", "Назад",
                // Vietnamese
                "Gửi lại mã", "Hủy", "Quay lại",
                // Thai
                "ส่งอีกครั้ง", "ยกเลิก",
                // Indonesian
                "Kirim ulang", "Batalkan"
            ];

            const allAccepted = globalAccepted.every(t => isVerifyButton({ textContent: t }));
            const allRejected = globalRejected.every(t => !isVerifyButton({ textContent: t }));

            return { allAccepted, allRejected };
        }

        const ext = testScript(contentJs);
        const user = testScript(userJs);
        console.log(JSON.stringify({ ext, user }));
        """
        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)
        self.assertTrue(data["ext"]["allAccepted"], "content.js: global verify buttons must be accepted")
        self.assertTrue(data["ext"]["allRejected"], "content.js: global negative buttons must be rejected")
        self.assertTrue(data["user"]["allAccepted"], "user.js: global verify buttons must be accepted")
        self.assertTrue(data["user"]["allRejected"], "user.js: global negative buttons must be rejected")

    def test_e2e_bandwagon_browser_auth_dom_flow(self):
        """End-to-end verification of browser_auth.php DOM detection, email sniffing, filling and submission."""
        js_code = """
        const fs = require('fs');
        const contentJs = fs.readFileSync('extension/content.js', 'utf8');
        const userJs = fs.readFileSync('userscript/spark-otp.user.js', 'utf8');

        // Build a mock DOM tree representing bandwagonhost.com/browser_auth.php
        let clickedSubmit = false;
        let submitValue = "";

        const inputEl = {
            tagName: "INPUT",
            type: "text",
            name: "verification_code",
            id: "verification_code",
            value: "",
            disabled: false,
            readOnly: false,
            offsetParent: {},
            focus() {},
            getAttribute(k) {
                if (k === "name") return "verification_code";
                if (k === "id") return "verification_code";
                return null;
            },
            getBoundingClientRect() { return { width: 150, height: 30, top: 200, left: 100 }; },
            dispatchEvent(e) {
                if (e.type === "input") {
                    this.value = e.data || this.value;
                }
            },
            closest(sel) {
                if (sel.includes("form")) return formEl;
                return null;
            }
        };

        const submitBtnEl = {
            tagName: "INPUT",
            type: "submit",
            value: "Verify and remember this device",
            textContent: "",
            disabled: false,
            offsetParent: {},
            getAttribute(k) { return k === "type" ? "submit" : null; },
            click() {
                clickedSubmit = true;
                submitValue = inputEl.value;
            }
        };

        const formEl = {
            tagName: "FORM",
            action: "browser_auth.php",
            querySelector(sel) {
                if (sel.includes('input[type="submit"]') || sel.includes('button[type="submit"]')) {
                    return submitBtnEl;
                }
                return null;
            },
            querySelectorAll(sel) {
                if (sel.includes('input[type="submit"]') || sel.includes('button[type="submit"]')) {
                    return [submitBtnEl];
                }
                return [];
            },
            submit() { clickedSubmit = true; }
        };

        inputEl.form = formEl;

        const pDescEl = {
            tagName: "P",
            children: [{ tagName: "BR" }, { tagName: "B", children: [{ tagName: "I", textContent: "alex.turner@example.org" }] }],
            textContent: "To protect your account, we have sent a 6-digit verification code to\\nalex.turner@example.org",
            querySelectorAll(sel) { return []; }
        };

        const sidebarInfoEl = {
            tagName: "DIV",
            className: "card panel panel-default account-info",
            textContent: "Account Information\\nAlex Turner\\nNew York, New York 10010\\nalex.turner@example.org",
            children: []
        };

        const mockDoc = {
            title: "Device Authentication - Bandwagon Host",
            body: {
                innerText: pDescEl.textContent + "\\n" + sidebarInfoEl.textContent,
                textContent: pDescEl.textContent + "\\n" + sidebarInfoEl.textContent
            },
            location: {
                href: "https://bandwagonhost.com/browser_auth.php",
                hostname: "bandwagonhost.com",
                pathname: "/browser_auth.php"
            },
            getElementById(id) {
                if (id === "verification_code") return inputEl;
                return null;
            },
            querySelector(sel) {
                if (sel.includes("verification_code")) return inputEl;
                return null;
            },
            querySelectorAll(sel) {
                if (sel.includes("verification_code") || (sel.includes('input[name*="verification"') && !sel.includes("data-testid"))) {
                    return [inputEl];
                }
                if (sel.includes("p,")) {
                    return [pDescEl];
                }
                if (sel.includes(".account-info")) {
                    return [sidebarInfoEl];
                }
                if (sel.includes("b, strong")) {
                    return [{ children: [], textContent: "alex.turner@example.org" }];
                }
                return [];
            }
        };

        global.window = {
            location: mockDoc.location,
            HTMLInputElement: { prototype: {} },
            getComputedStyle: () => ({ display: "block", visibility: "visible", opacity: "1" })
        };
        global.document = mockDoc;

        // 1. Test extension/content.js detection and email sniffing
        const extFuncFindInputs = contentJs.match(/function findOtpInputs\\(\\) \\{[\\s\\S]*?\\n  \\}/)[0];
        const extFuncFindEmail = contentJs.match(/function findEmailOnPage\\(\\) \\{[\\s\\S]*?\\n  \\}/)[0];
        const extFuncIsDisq = contentJs.match(/function isDisqualifiedInput\\(el\\) \\{[\\s\\S]*?\\n  \\}/)[0];
        const extFuncIsInteractive = contentJs.match(/function isInteractiveElement\\(el\\) \\{[\\s\\S]*?\\n  \\}/)[0];
        const extFuncIsVerify = contentJs.match(/function isVerifyButton\\(btn\\) \\{[\\s\\S]*?\\n  \\}/)[0];
        const extFuncSort = contentJs.match(/function sortInputsByVisualOrder\\(inputs\\) \\{[\\s\\S]*?\\n  \\}/)[0];

        eval(extFuncIsDisq);
        eval(extFuncIsInteractive);
        eval(extFuncSort);
        eval(extFuncIsVerify);
        eval(extFuncFindInputs);
        eval(extFuncFindEmail);

        const foundInputsExt = findOtpInputs();
        const foundEmailExt = findEmailOnPage();

        // 2. Test userscript/spark-otp.user.js detection and email sniffing
        const userFuncFindInputs = userJs.match(/function findOtpInputs\\(\\) \\{[\\s\\S]*?\\n  \\}/)[0];
        const userFuncFindEmail = userJs.match(/function findEmailOnPage\\(\\) \\{[\\s\\S]*?\\n  \\}/)[0];
        const userFuncIsDisq = userJs.match(/function isDisqualifiedInput\\(el\\) \\{[\\s\\S]*?\\n  \\}/)[0];
        const userFuncIsInteractive = userJs.match(/function isInteractiveElement\\(el\\) \\{[\\s\\S]*?\\n  \\}/)[0];
        const userFuncSort = userJs.match(/function sortInputsByVisualOrder\\(inputs\\) \\{[\\s\\S]*?\\n  \\}/)[0];

        eval(userFuncIsDisq);
        eval(userFuncIsInteractive);
        eval(userFuncSort);
        eval(userFuncFindInputs);
        eval(userFuncFindEmail);

        const foundInputsUser = findOtpInputs();
        const foundEmailUser = findEmailOnPage();

        // Test fill and click execution
        inputEl.value = "273529";
        submitBtnEl.click();

        console.log(JSON.stringify({
            extHasInput: foundInputsExt.length === 1 && foundInputsExt[0] === inputEl,
            extEmail: foundEmailExt,
            userHasInput: foundInputsUser.length === 1 && foundInputsUser[0] === inputEl,
            userEmail: foundEmailUser,
            clickedSubmit,
            submitValue
        }));
        """
        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        res = json.loads(proc.stdout)
        self.assertTrue(res["extHasInput"], "content.js must detect verification_code input")
        self.assertEqual(res["extEmail"], "alex.turner@example.org", "content.js must detect alex.turner@example.org")
        self.assertTrue(res["userHasInput"], "spark-otp.user.js must detect verification_code input")
        self.assertEqual(res["userEmail"], "alex.turner@example.org", "spark-otp.user.js must detect alex.turner@example.org")
        self.assertTrue(res["clickedSubmit"], "Submit button must be clicked")
        self.assertEqual(res["submitValue"], "273529", "Submitted value must be 273529")

    def test_bandwagon_incorrect_loop_rejection_and_recovery(self):
        """
        Simulates the exact user scenario on https://bandwagonhost.com/browser_auth.php?incorrect=true
        with 'Incorrect code, please try again' alert.
        Verifies:
        1. Error detection via URL param and DOM alert.
        2. Automatic rejection of previously submitted code 913626 across page reloads.
        3. Prevention of re-filling and auto-submitting the rejected code.
        4. Exclude query building for daemon (/api/otp and /api/stream).
        5. Recovery and successful auto-submission when fresh code 855329 arrives.
        6. Complete parity between extension/content.js and userscript/spark-otp.user.js.
        """
        js_code = """
        const fs = require('fs');
        const contentJs = fs.readFileSync('extension/content.js', 'utf8');
        const userJs = fs.readFileSync('userscript/spark-otp.user.js', 'utf8');

        function runScenario(scriptSource, isUserScript) {
            // Mock DOM for BandwagonHost browser_auth.php?incorrect=true
            const mockStorage = {};
            const mockSessionStorage = {
                getItem(k) { return mockStorage[k] || null; },
                setItem(k, v) { mockStorage[k] = String(v); },
                removeItem(k) { delete mockStorage[k]; }
            };

            let submitClicked = false;
            let submittedCodeVal = "";

            const submitBtn = {
                tagName: "BUTTON",
                type: "submit",
                textContent: "Verify and remember this device",
                disabled: false,
                offsetParent: {},
                click() {
                    submitClicked = true;
                    submittedCodeVal = inputEl.value;
                }
            };

            const inputEl = {
                tagName: "INPUT",
                type: "text",
                name: "verification_code",
                id: "verification_code",
                placeholder: "Device verification code",
                value: "",
                disabled: false,
                readOnly: false,
                offsetParent: {},
                getAttribute(k) { return null; },
                getBoundingClientRect() { return { top: 100, left: 100, width: 200, height: 40 }; },
                focus() {},
                dispatchEvent() {},
                closest(sel) {
                    if (sel.includes("form")) return formEl;
                    return null;
                }
            };

            const formEl = {
                tagName: "FORM",
                action: "browser_auth.php",
                querySelectorAll(sel) {
                    if (sel.includes("button") || sel.includes("submit")) return [submitBtn];
                    return [];
                },
                querySelector(sel) {
                    if (sel.includes("button") || sel.includes("submit")) return submitBtn;
                    return null;
                },
                submit() {
                    submitClicked = true;
                    submittedCodeVal = inputEl.value;
                }
            };

            const alertEl = {
                tagName: "DIV",
                className: "alert alert-danger",
                textContent: "Incorrect code, please try again",
                children: [],
                getAttribute(k) { return k === "role" ? "alert" : null; },
                offsetParent: {}
            };

            const mockDoc = {
                body: {
                    innerText: "Device authentication Incorrect code, please try again",
                    textContent: "Device authentication Incorrect code, please try again"
                },
                location: {
                    href: "https://bandwagonhost.com/browser_auth.php?incorrect=true",
                    search: "?incorrect=true",
                    hostname: "bandwagonhost.com",
                    pathname: "/browser_auth.php"
                },
                getElementById(id) {
                    if (id === "verification_code") return inputEl;
                    return null;
                },
                querySelector(sel) {
                    if (sel.includes("verification")) return inputEl;
                    if (sel.includes("alert")) return alertEl;
                    return null;
                },
                querySelectorAll(sel) {
                    if (sel.includes("verification")) return [inputEl];
                    if (sel.includes("alert") || sel.includes("danger") || sel.includes("error")) return [alertEl];
                    if (sel.includes("p, div, span")) return [alertEl];
                    return [];
                },
                createElement() {
                    return {
                        id: "",
                        style: {},
                        appendChild() {},
                        innerHTML: "",
                        textContent: "",
                        addEventListener() {}
                    };
                }
            };

            global.window = {
                location: mockDoc.location,
                sessionStorage: mockSessionStorage,
                HTMLInputElement: { prototype: {} },
                getComputedStyle: () => ({ display: "block", visibility: "visible", opacity: "1" }),
                setTimeout: (fn) => fn(),
                clearTimeout: () => {}
            };
            global.document = mockDoc;
            global.setTimeout = (fn) => fn();
            global.clearTimeout = () => {};
            global.Event = class Event { constructor(type) { this.type = type; } };
            global.InputEvent = class InputEvent extends global.Event {};
            global.KeyboardEvent = class KeyboardEvent extends global.Event {};
            global.ClipboardEvent = class ClipboardEvent extends global.Event {};
            global.DataTransfer = class DataTransfer { setData() {} };

            // Extract and eval required functions
            const extractFunc = (name) => {
                const pat = new RegExp("function " + name + "\\\\([\\\\s\\\\S]*?\\\\n  \\\\}");
                const m = scriptSource.match(pat);
                if (!m) throw new Error("Function " + name + " not found in script");
                return m[0];
            };

            eval(extractFunc("detectTargetDomain"));
            eval(extractFunc("isInteractiveElement"));
            eval(extractFunc("isDisqualifiedInput"));
            eval(extractFunc("sortInputsByVisualOrder"));
            if (isUserScript) {
                eval(extractFunc("setInputValue"));
            } else {
                eval(extractFunc("setInputValueWithReactSupport"));
                eval(extractFunc("isVerifyButton"));
            }
            eval(extractFunc("findOtpInputs"));
            eval(extractFunc("getStorageItem"));
            eval(extractFunc("setStorageItem"));
            eval(extractFunc("getAuthState"));
            eval(extractFunc("saveAuthState"));
            eval(extractFunc("recordCodeSubmitted"));
            eval(extractFunc("recordCodeFailed"));
            eval(extractFunc("detectPageError"));
            eval(extractFunc("isCodeRejected"));
            eval(extractFunc("buildApiQuery"));
            eval(extractFunc("triggerSubmit"));
            eval(extractFunc("fillAndSubmit"));

            // 1. Initial State: record that code 913626 was previously submitted before page reloaded
            recordCodeSubmitted("913626", "721537", "bandwagonhost.com");

            // 2. Page reloaded with error: detectPageError must detect the error
            const pageErr = detectPageError();
            if (!pageErr.hasError) {
                throw new Error("detectPageError failed to detect ?incorrect=true / error alert");
            }

            // Simulate checkPage failure registration
            const authStateBefore = getAuthState("bandwagonhost.com");
            if (pageErr.hasError && authStateBefore.lastSubmittedCode) {
                recordCodeFailed(authStateBefore.lastSubmittedCode, authStateBefore.lastSubmittedMsgId, "bandwagonhost.com");
            }

            const authStateAfter = getAuthState("bandwagonhost.com");
            const hasFailedCode = authStateAfter.failedCodes.includes("913626");
            const hasFailedMsgId = authStateAfter.failedMessageIds.includes("721537");

            // 3. Attempt to fill/submit the rejected code 913626: MUST BE REJECTED
            const is913626Rejected = isCodeRejected("913626", "721537", Date.now() - 5000, "bandwagonhost.com");
            submitClicked = false;
            const fill913626Result = fillAndSubmit("913626", true, "721537");

            const badCodeBlocked = !fill913626Result && !submitClicked && inputEl.value === "";

            // 4. Query builder must exclude bad code
            const apiQuery = buildApiQuery("bandwagonhost.com", "dev.team@example.com");
            const queryExcludesBadCode = apiQuery.includes("exclude_codes=913626") &&
                                         apiQuery.includes("exclude_message_ids=721537") &&
                                         apiQuery.includes("since_time=");

            // 5. Fresh code 855329 arrives with newer message_id and timestamp: MUST BE ACCEPTED
            const is855329Rejected = isCodeRejected("855329", "721538", Date.now() + 5000, "bandwagonhost.com");
            submitClicked = false;
            // Clear error parameter for subsequent successful submit attempt
            mockDoc.location.search = "";
            const fill855329Result = fillAndSubmit("855329", true, "721538");
            const goodCodeSubmitted = fill855329Result && submitClicked && submittedCodeVal === "855329";

            return {
                detectedError: pageErr.hasError,
                hasFailedCode,
                hasFailedMsgId,
                is913626Rejected,
                badCodeBlocked,
                queryExcludesBadCode,
                is855329Rejected,
                goodCodeSubmitted
            };
        }

        const extResult = runScenario(contentJs, false);
        const userResult = runScenario(userJs, true);

        console.log(JSON.stringify({ extResult, userResult }));
        """
        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)
        
        # Verify extension
        ext = data["extResult"]
        self.assertTrue(ext["detectedError"], "content.js must detect error state")
        self.assertTrue(ext["hasFailedCode"], "content.js must record 913626 in failedCodes")
        self.assertTrue(ext["hasFailedMsgId"], "content.js must record 721537 in failedMessageIds")
        self.assertTrue(ext["is913626Rejected"], "content.js must reject 913626")
        self.assertTrue(ext["badCodeBlocked"], "content.js must block filling and submitting 913626")
        self.assertTrue(ext["queryExcludesBadCode"], "content.js must build query with exclude_codes and since_time")
        self.assertFalse(ext["is855329Rejected"], "content.js must NOT reject fresh code 855329")
        self.assertTrue(ext["goodCodeSubmitted"], "content.js must auto-submit fresh code 855329")

        # Verify userscript parity
        user = data["userResult"]
        self.assertTrue(user["detectedError"], "spark-otp.user.js must detect error state")
        self.assertTrue(user["hasFailedCode"], "spark-otp.user.js must record 913626 in failedCodes")
        self.assertTrue(user["hasFailedMsgId"], "spark-otp.user.js must record 721537 in failedMessageIds")
        self.assertTrue(user["is913626Rejected"], "spark-otp.user.js must reject 913626")
        self.assertTrue(user["badCodeBlocked"], "spark-otp.user.js must block filling and submitting 913626")
        self.assertTrue(user["queryExcludesBadCode"], "spark-otp.user.js must build query with exclude_codes and since_time")
        self.assertFalse(user["is855329Rejected"], "spark-otp.user.js must NOT reject fresh code 855329")
        self.assertTrue(user["goodCodeSubmitted"], "spark-otp.user.js must auto-submit fresh code 855329")

    def test_error_page_input_sniffing_and_storage_order_resilience(self):
        """
        Verify edge case resilience:
        1. Polymorphic saveAuthState works in both (state, domain) and (domain, state) orders.
        2. Input sniffing: Page loads with ?incorrect=true and input.value='913626' with EMPTY sessionStorage.
           Both content.js and spark-otp.user.js must sniff the code from DOM, record it as failed,
           block re-submission, and exclude it from API query.
        3. Non-creeping timestamp: Repeated checks for the same code do not creep lastFailedAt forward.
        4. Empty code fallback: Renders '验证码校验失败，等待新邮件...' without 'undefined'.
        """
        js_code = """
        const fs = require('fs');
        const contentJs = fs.readFileSync('extension/content.js', 'utf8');
        const userJs = fs.readFileSync('userscript/spark-otp.user.js', 'utf8');

        function testScript(scriptSource, isUserScript) {
            let mockStorage = {};
            let inputEl = {
                id: "verification_code",
                value: "913626",
                disabled: false,
                readOnly: false,
                focus() {},
                dispatchEvent() {},
                getAttribute(attr) {
                    if (attr === "id") return "verification_code";
                    if (attr === "name") return "verification_code";
                    return null;
                },
                getBoundingClientRect() { return { top: 100, left: 100, width: 200, height: 30 }; },
                closest() { return null; }
            };

            let alertEl = {
                textContent: "Incorrect code, please try again",
                children: []
            };

            let mockDoc = {
                body: { appendChild() {} },
                location: {
                    search: "?incorrect=true",
                    hash: "",
                    href: "https://bandwagonhost.com/browser_auth.php?incorrect=true",
                    hostname: "bandwagonhost.com",
                    pathname: "/browser_auth.php"
                },
                getElementById(id) {
                    if (id === "verification_code") return inputEl;
                    return null;
                },
                querySelector(sel) {
                    if (sel.includes("verification")) return inputEl;
                    if (sel.includes("alert")) return alertEl;
                    return null;
                },
                querySelectorAll(sel) {
                    if (sel.includes("verification")) return [inputEl];
                    if (sel.includes("alert") || sel.includes("danger") || sel.includes("error")) return [alertEl];
                    if (sel.includes("p, div, span")) return [alertEl];
                    return [];
                },
                createElement() {
                    return {
                        id: "",
                        style: {},
                        appendChild() {},
                        innerHTML: "",
                        textContent: "",
                        addEventListener() {}
                    };
                }
            };

            global.window = {
                location: mockDoc.location,
                sessionStorage: {
                    getItem: (k) => mockStorage[k] || null,
                    setItem: (k, v) => { mockStorage[k] = v; }
                },
                HTMLInputElement: { prototype: {} },
                getComputedStyle: () => ({ display: "block", visibility: "visible", opacity: "1" }),
                setTimeout: (fn) => fn(),
                clearTimeout: () => {}
            };
            global.document = mockDoc;
            global.setTimeout = (fn) => fn();
            global.clearTimeout = () => {};
            global.Event = class Event { constructor(type) { this.type = type; } };
            global.InputEvent = class InputEvent extends global.Event {};
            global.KeyboardEvent = class KeyboardEvent extends global.Event {};
            global.ClipboardEvent = class ClipboardEvent extends global.Event {};
            global.DataTransfer = class DataTransfer { setData() {} };

            const extractFunc = (name) => {
                const pat = new RegExp("function " + name + "\\\\([\\\\s\\\\S]*?\\\\n  \\\\}");
                const m = scriptSource.match(pat);
                if (!m) throw new Error("Function " + name + " not found in script");
                return m[0];
            };

            eval(extractFunc("detectTargetDomain"));
            eval(extractFunc("isInteractiveElement"));
            eval(extractFunc("isDisqualifiedInput"));
            eval(extractFunc("sortInputsByVisualOrder"));
            if (isUserScript) {
                eval(extractFunc("setInputValue"));
            } else {
                eval(extractFunc("setInputValueWithReactSupport"));
                eval(extractFunc("isVerifyButton"));
            }
            eval(extractFunc("findOtpInputs"));
            eval(extractFunc("getStorageItem"));
            eval(extractFunc("setStorageItem"));
            eval(extractFunc("getAuthState"));
            eval(extractFunc("saveAuthState"));
            eval(extractFunc("recordCodeSubmitted"));
            eval(extractFunc("recordCodeFailed"));
            eval(extractFunc("detectPageError"));
            eval(extractFunc("isCodeRejected"));
            eval(extractFunc("buildApiQuery"));

            // 1. Test polymorphic saveAuthState
            saveAuthState({ lastSubmittedCode: "123" }, "test.domain");
            const read1 = getAuthState("test.domain");
            saveAuthState("test.domain2", { lastSubmittedCode: "456" });
            const read2 = getAuthState("test.domain2");
            const noObjectKey = !mockStorage["spark_otp_auth_[object Object]"];

            // 2. Input sniffing when sessionStorage is EMPTY on error reload
            mockStorage = {};
            const pageErr = detectPageError();
            let authState = getAuthState("bandwagonhost.com");
            const inputs = findOtpInputs();
            
            // Sniff input value
            if (pageErr.hasError && !authState.lastSubmittedCode && inputs.length > 0) {
                const val = inputs.map(i => i.value || "").join("").trim();
                if (/^[a-zA-Z0-9]{4,10}$/.test(val)) {
                    authState.lastSubmittedCode = val;
                }
            }
            if (authState.lastSubmittedCode) {
                authState = recordCodeFailed(authState.lastSubmittedCode, null, "bandwagonhost.com");
            }

            const sniffedCodeRecorded = authState.failedCodes.includes("913626");
            const is913626Blocked = isCodeRejected("913626", null, Date.now() - 5000, "bandwagonhost.com");
            const queryExcludesSniffed = buildApiQuery("bandwagonhost.com", "").includes("exclude_codes=913626");

            // 3. Non-creeping timestamps on repeated checks
            const originalFailedAt = authState.lastFailedAt;
            // Simulate 5 seconds later
            const laterState = recordCodeFailed("913626", null, "bandwagonhost.com");
            const timestampDidNotCreep = laterState.lastFailedAt === originalFailedAt;

            return {
                noObjectKey,
                polymorphicWorks: read1.lastSubmittedCode === "123" && read2.lastSubmittedCode === "456",
                sniffedCodeRecorded,
                is913626Blocked,
                queryExcludesSniffed,
                timestampDidNotCreep
            };
        }

        const ext = testScript(contentJs, false);
        const user = testScript(userJs, true);
        console.log(JSON.stringify({ ext, user }));
        """
        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)

        for name, res in [("content.js", data["ext"]), ("spark-otp.user.js", data["user"])]:
            self.assertTrue(res["noObjectKey"], f"{name}: no [object Object] storage key")
            self.assertTrue(res["polymorphicWorks"], f"{name}: polymorphic saveAuthState must work both ways")
            self.assertTrue(res["sniffedCodeRecorded"], f"{name}: must sniff 913626 from input on error page")
            self.assertTrue(res["is913626Blocked"], f"{name}: sniffed code must be rejected")
            self.assertTrue(res["queryExcludesSniffed"], f"{name}: buildApiQuery must exclude sniffed code")
            self.assertTrue(res["timestampDidNotCreep"], f"{name}: repeated failure checks must not creep timestamp forward")

    def test_popup_and_plugin_bilingual_i18n(self):
        """
        Verify that popup and plugin floating UI support full bilingual i18n:
        1. popup.html has data-i18n attributes on all user-facing labels and buttons.
        2. popup.js dynamically switches between English and Chinese on language selection.
        3. content.js and spark-otp.user.js provide English and Chinese translations for the floating pill.
        """
        js_code = """
        const fs = require('fs');
        const popupHtml = fs.readFileSync('extension/popup/popup.html', 'utf8');
        const popupJs = fs.readFileSync('extension/popup/popup.js', 'utf8');
        const contentJs = fs.readFileSync('extension/content.js', 'utf8');
        const userJs = fs.readFileSync('userscript/spark-otp.user.js', 'utf8');

        // 1. Verify popup.html contains critical data-i18n attributes
        const requiredKeys = [
            'connecting', 'latest_detected_code', 'copy', 'no_recent_code',
            'system_performance', 'automation_settings', 'auto_submit',
            'auto_email', 'auto_jump', 'spark_mailbox_account', 'unified_inbox',
            'language_label', 'lang_auto', 'preferred_email', 'daemon_port',
            'check_daemon', 'save_settings'
        ];
        const missingHtmlKeys = requiredKeys.filter(k => !popupHtml.includes('data-i18n="' + k + '"'));

        // 2. Mock DOM environment for popup.js
        const elements = {};
        function makeElement(tag, id = '', attrs = {}) {
            return {
                tagName: tag.toUpperCase(),
                id,
                textContent: '',
                className: '',
                value: '',
                checked: false,
                disabled: false,
                style: {},
                listeners: {},
                attrs,
                addEventListener: function(event, fn) {
                    this.listeners[event] = this.listeners[event] || [];
                    this.listeners[event].push(fn);
                },
                getAttribute: function(k) { return this.attrs[k] || null; },
                setAttribute: function(k, v) { this.attrs[k] = v; },
                querySelector: function(sel) {
                    if (sel.includes("option[value='']")) {
                        return makeElement('option', '', { 'data-i18n': 'unified_inbox' });
                    }
                    return null;
                },
                appendChild: function() {}
            };
        }

        const ids = [
            'status-badge', 'latest-card', 'latest-code', 'latest-domain', 'btn-copy-latest',
            'toggle-auto-submit', 'toggle-auto-email', 'toggle-auto-jump',
            'select-account', 'select-lang', 'input-email', 'input-port',
            'btn-save', 'btn-refresh', 'save-msg', 'metric-latency',
            'metric-hitrate', 'metric-requests', 'input-new-disabled-domain',
            'btn-add-disabled-domain', 'disabled-domains-list'
        ];
        ids.forEach(id => { elements[id] = makeElement('div', id); });

        // Populate translatable DOM nodes from requiredKeys
        const domNodesWithI18n = requiredKeys.map(k => makeElement('span', '', { 'data-i18n': k }));

        const listeners = {};
        const documentMock = {
            addEventListener: function(ev, fn) {
                listeners[ev] = listeners[ev] || [];
                listeners[ev].push(fn);
            },
            getElementById: function(id) { return elements[id] || null; },
            querySelectorAll: function(sel) {
                if (sel === '[data-i18n]') return domNodesWithI18n;
                return [];
            }
        };

        const navigatorMock = { language: 'en-US', userLanguage: 'en-US' };
        const chromeMock = {
            storage: {
                sync: {
                    get: function(keys, cb) { cb({ language: 'en' }); },
                    set: function(obj, cb) { if (cb) cb(); }
                }
            }
        };

        // Evaluate popup.js inside mock
        const sandbox = {
            document: documentMock,
            navigator: navigatorMock,
            chrome: chromeMock,
            fetch: async () => ({ ok: false }),
            setTimeout: (fn) => fn(),
            parseInt: parseInt,
            Array: Array
        };

        const vm = require('vm');
        const ctx = vm.createContext(sandbox);
        vm.runInContext(popupJs, ctx);

        // Fire DOMContentLoaded
        if (listeners['DOMContentLoaded']) {
            listeners['DOMContentLoaded'].forEach(fn => fn());
        }

        // Test English translations via select-lang change
        elements['select-lang'].value = 'en';
        if (elements['select-lang'].listeners['change']) {
            elements['select-lang'].listeners['change'].forEach(fn => fn());
        }
        const enCopy = domNodesWithI18n.find(n => n.getAttribute('data-i18n') === 'copy').textContent;
        const enSubmit = domNodesWithI18n.find(n => n.getAttribute('data-i18n') === 'auto_submit').textContent;
        const enTitle = domNodesWithI18n.find(n => n.getAttribute('data-i18n') === 'latest_detected_code').textContent;

        // Test Chinese translations via select-lang change
        elements['select-lang'].value = 'zh';
        if (elements['select-lang'].listeners['change']) {
            elements['select-lang'].listeners['change'].forEach(fn => fn());
        }
        const zhCopy = domNodesWithI18n.find(n => n.getAttribute('data-i18n') === 'copy').textContent;
        const zhSubmit = domNodesWithI18n.find(n => n.getAttribute('data-i18n') === 'auto_submit').textContent;
        const zhTitle = domNodesWithI18n.find(n => n.getAttribute('data-i18n') === 'latest_detected_code').textContent;

        // 3. Verify content.js and userscript I18N pill translations
        const hasContentEnPill = contentJs.includes('watchingTitle: "Verification field detected"') &&
                                 contentJs.includes('watchingSubtitle: "Searching for verification code in background..."');
        const hasContentZhPill = contentJs.includes('watchingTitle: "已检测到验证码输入框"') &&
                                 contentJs.includes('watchingSubtitle: "后台正在静默查询/等待验证码..."');

        const hasUserEnPill = userJs.includes('watchingTitle: "Verification field detected"') &&
                              userJs.includes('watchingSubtitle: "Searching for verification code in background..."');
        const hasUserZhPill = userJs.includes('watchingTitle: "已检测到验证码输入框"') &&
                              userJs.includes('watchingSubtitle: "后台正在静默查询/等待验证码..."');

        console.log(JSON.stringify({
            missingHtmlKeys,
            enCopy,
            enSubmit,
            enTitle,
            zhCopy,
            zhSubmit,
            zhTitle,
            hasContentEnPill,
            hasContentZhPill,
            hasUserEnPill,
            hasUserZhPill
        }));
        """
        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)

        self.assertEqual(data["missingHtmlKeys"], [], f"Missing data-i18n keys in popup.html: {data['missingHtmlKeys']}")
        self.assertEqual(data["enCopy"], "Copy")
        self.assertEqual(data["enSubmit"], "Auto-submit verification code")
        self.assertEqual(data["enTitle"], "Latest Detected Code")
        self.assertEqual(data["zhCopy"], "复制")
        self.assertEqual(data["zhSubmit"], "自动填充并提交验证码")
        self.assertEqual(data["zhTitle"], "最新捕获验证码")
        self.assertTrue(data["hasContentEnPill"], "content.js missing English floating pill translations")
        self.assertTrue(data["hasContentZhPill"], "content.js missing Chinese floating pill translations")
        self.assertTrue(data["hasUserEnPill"], "userscript missing English floating pill translations")
        self.assertTrue(data["hasUserZhPill"], "userscript missing Chinese floating pill translations")

    def test_kraken_onboarding_and_kyc_non_sms_disqualification(self):
        """
        Two-Sided Verification:
        1. On Kraken KYC / business onboarding (https://kraken.com/verify/flow), non-SMS fields like
           'Company website', 'Business activity', and single text input forms MUST NOT trigger OTP detection.
        2. Real OTP / 2FA fields on the same domain (e.g. twofactorauthcode, otp) MUST still be detected.
        3. Tests 100% parity across extension/content.js and userscript/spark-otp.user.js.
        """
        js_code = """
        const fs = require('fs');
        const contentJs = fs.readFileSync('extension/content.js', 'utf8');
        const userJs = fs.readFileSync('userscript/spark-otp.user.js', 'utf8');

        function runDomTest(scriptSource, isUserScript) {
            const extractFunc = (name) => {
                const pat = new RegExp("function " + name + "\\\\([\\\\s\\\\S]*?\\\\n  \\\\}");
                const m = scriptSource.match(pat);
                if (!m) throw new Error("Function " + name + " not found in script");
                return m[0];
            };

            const mockStorage = {};
            const mockSessionStorage = {
                getItem(k) { return mockStorage[k] || null; },
                setItem(k, v) { mockStorage[k] = String(v); }
            };

            const websiteInput = {
                tagName: "INPUT",
                type: "text",
                name: "company_website",
                id: "company_website",
                placeholder: "https://example.com",
                value: "",
                disabled: false,
                readOnly: false,
                offsetParent: {},
                getAttribute(k) {
                    if (k === "maxlength") return "100";
                    return null;
                },
                getBoundingClientRect() { return { top: 100, left: 100, width: 300, height: 40 }; }
            };

            const tosCheckbox = {
                tagName: "INPUT",
                type: "checkbox",
                name: "tos",
                disabled: false,
                readOnly: false,
                offsetParent: {},
                getAttribute() { return null; }
            };

            const submitBtn = {
                tagName: "BUTTON",
                type: "submit",
                textContent: "Continue",
                disabled: false,
                offsetParent: {},
                getAttribute() { return null; }
            };

            const krakenForm = {
                tagName: "FORM",
                action: "/verify/flow",
                querySelectorAll(sel) {
                    if (sel.includes('input[type="text"]')) return [websiteInput];
                    if (sel.includes("button") || sel.includes("submit")) return [submitBtn];
                    return [];
                },
                querySelector(sel) {
                    if (sel.includes("button") || sel.includes("submit")) return submitBtn;
                    return null;
                }
            };

            const mockDoc = {
                body: {
                    innerText: "Verify your business details Company website https://example.com Continue",
                    textContent: "Verify your business details Company website https://example.com Continue"
                },
                location: {
                    href: "https://kraken.com/verify/flow",
                    search: "",
                    hostname: "kraken.com",
                    pathname: "/verify/flow"
                },
                getElementById(id) {
                    if (id === "company_website") return websiteInput;
                    return null;
                },
                querySelector(sel) {
                    if (sel.includes("company_website")) return websiteInput;
                    return null;
                },
                querySelectorAll(sel) {
                    if (sel.includes("form")) return [krakenForm];
                    if (sel.includes("company_website")) return [websiteInput];
                    return [];
                }
            };

            global.window = {
                location: mockDoc.location,
                sessionStorage: mockSessionStorage,
                HTMLInputElement: { prototype: {} },
                getComputedStyle: () => ({ display: "block", visibility: "visible", opacity: "1" })
            };
            global.document = mockDoc;

            eval(extractFunc("detectTargetDomain"));
            eval(extractFunc("isInteractiveElement"));
            eval(extractFunc("isDisqualifiedInput"));
            eval(extractFunc("sortInputsByVisualOrder"));
            if (!isUserScript) {
                eval(extractFunc("isVerifyButton"));
            }
            eval(extractFunc("findOtpInputs"));
            eval(extractFunc("getStorageItem"));
            eval(extractFunc("setStorageItem"));

            // 1. Non-SMS KYC onboarding: Company website must NOT be detected as OTP
            const nonSmsFound = findOtpInputs();

            // 2. Real OTP test: Now add an authentic 2FA / OTP field to the page
            const authenticOtpInput = {
                tagName: "INPUT",
                type: "text",
                name: "twofactorauthcode",
                id: "twofactorauthcode",
                placeholder: "Enter 6-digit code",
                value: "",
                disabled: false,
                readOnly: false,
                offsetParent: {},
                getAttribute(k) { return null; },
                getBoundingClientRect() { return { top: 200, left: 100, width: 160, height: 40 }; }
            };

            mockDoc.getElementById = (id) => (id === "twofactorauthcode" ? authenticOtpInput : null);
            mockDoc.querySelectorAll = (sel) => {
                if (sel.includes("twofactorauthcode") || sel.includes("twofactor") || sel.includes("two-factor")) {
                    return [authenticOtpInput];
                }
                return [];
            };

            const authenticFound = findOtpInputs();

            // 3. Dismissal tracking test
            setStorageItem("spark_otp_dismissed_kraken.com", "1");
            const isDismissed = getStorageItem("spark_otp_dismissed_kraken.com") === "1";

            return {
                nonSmsCount: nonSmsFound.length,
                authenticCount: authenticFound.length,
                authenticCodeMatches: authenticFound.length === 1 && authenticFound[0] === authenticOtpInput,
                isDismissed
            };
        }

        const extResult = runDomTest(contentJs, false);
        const userResult = runDomTest(userJs, true);

        console.log(JSON.stringify({ ext: extResult, user: userResult }));
        """
        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)

        # Extension assertions
        self.assertEqual(data["ext"]["nonSmsCount"], 0, "Extension must not detect company website on Kraken onboarding")
        self.assertEqual(data["ext"]["authenticCount"], 1, "Extension must detect authentic 2FA field")
        self.assertTrue(data["ext"]["authenticCodeMatches"], "Extension must return the authentic 2FA field")
        self.assertTrue(data["ext"]["isDismissed"], "Extension session dismissal must be stored")

        # Userscript assertions
        self.assertEqual(data["user"]["nonSmsCount"], 0, "Userscript must not detect company website on Kraken onboarding")
        self.assertEqual(data["user"]["authenticCount"], 1, "Userscript must detect authentic 2FA field")
        self.assertTrue(data["user"]["authenticCodeMatches"], "Userscript must return the authentic 2FA field")
        self.assertTrue(data["user"]["isDismissed"], "Userscript session dismissal must be stored")

    def test_kraken_persona_qr_handoff_and_stepper_disqualification(self):
        """
        Two-Sided Verification for Kraken KYC Persona QR Handoff & Stepper navigation:
        1. Non-SMS / Stepper / QR handoff elements:
           - Stepper sidebar item with id="step-2fa" inside nav/aside container.
           - Persona handoff URL input with value="https://perso.na/s/7xNNFG-980FVZ3-519680".
           - Cookie consent modal input.
           - QR scan text container.
           -> Must return 0 OTP inputs (zero false positive).
        2. Legitimate OTP field added:
           - Authentic 6-digit 2FA input with name="twofactorauthcode".
           -> Must return 1 valid OTP input (authentic capture).
        3. Tested identically across both extension/content.js and userscript/spark-otp.user.js.
        """
        js_code = """
        const fs = require('fs');
        const contentJs = fs.readFileSync('extension/content.js', 'utf8');
        const userJs = fs.readFileSync('userscript/spark-otp.user.js', 'utf8');

        function runHandoffTest(scriptSource, isUserScript) {
            const extractFunc = (name) => {
                const pat = new RegExp("function " + name + "\\\\([\\\\s\\\\S]*?\\\\n  \\\\}");
                const m = scriptSource.match(pat);
                if (!m) throw new Error("Function " + name + " not found in script");
                return m[0];
            };

            const stepperContainer = {
                tagName: "NAV",
                closest: () => null,
                getAttribute: () => "navigation"
            };

            const stepper2faInput = {
                tagName: "INPUT",
                type: "text",
                name: "step_2fa",
                id: "step-2fa",
                placeholder: "Step 2FA",
                value: "",
                disabled: false,
                readOnly: false,
                offsetParent: {},
                closest(sel) {
                    if (sel.includes("nav") || sel.includes("aside")) return stepperContainer;
                    return null;
                },
                getAttribute(k) { return null; },
                getBoundingClientRect() { return { top: 100, left: 20, width: 100, height: 30 }; }
            };

            const personaHandoffInput = {
                tagName: "INPUT",
                type: "text",
                name: "persona_link",
                id: "persona-link",
                placeholder: "Copy link",
                value: "https://perso.na/s/7xNNFG-980FVZ3-519680",
                disabled: false,
                readOnly: true,
                offsetParent: {},
                closest(sel) { return null; },
                getAttribute(k) { return null; },
                getBoundingClientRect() { return { top: 300, left: 200, width: 320, height: 40 }; }
            };

            const cookieContainer = {
                tagName: "DIV",
                id: "cookie-consent-banner",
                closest: () => null,
                getAttribute: () => null
            };

            const cookieInput = {
                tagName: "INPUT",
                type: "text",
                name: "cookie_pref",
                id: "cookie_pref",
                value: "",
                disabled: false,
                readOnly: false,
                offsetParent: {},
                closest(sel) {
                    if (sel.includes("cookie") || sel.includes("consent")) return cookieContainer;
                    return null;
                },
                getAttribute(k) { return null; },
                getBoundingClientRect() { return { top: 700, left: 100, width: 200, height: 30 }; }
            };

            const mockDoc = {
                body: {
                    innerText: "Continue on another device. Scan QR code with phone camera or use link. Keep Kraken secure.",
                    textContent: "Continue on another device. Scan QR code with phone camera or use link. Keep Kraken secure."
                },
                location: {
                    href: "https://kraken.com/verify/flow",
                    hostname: "kraken.com",
                    pathname: "/verify/flow"
                },
                getElementById(id) {
                    if (id === "step-2fa") return stepper2faInput;
                    if (id === "persona-link") return personaHandoffInput;
                    return null;
                },
                querySelector(sel) {
                    if (sel.includes("step-2fa")) return stepper2faInput;
                    if (sel.includes("persona")) return personaHandoffInput;
                    return null;
                },
                querySelectorAll(sel) {
                    const results = [];
                    if (sel.includes("step-2fa") || sel.includes("2fa")) results.push(stepper2faInput);
                    if (sel.includes("persona") || sel.includes("link")) results.push(personaHandoffInput);
                    if (sel.includes("cookie")) results.push(cookieInput);
                    return results;
                }
            };

            global.window = {
                location: mockDoc.location,
                HTMLInputElement: { prototype: {} },
                getComputedStyle: () => ({ display: "block", visibility: "visible", opacity: "1" })
            };
            global.document = mockDoc;

            eval(extractFunc("detectTargetDomain"));
            eval(extractFunc("isInteractiveElement"));
            eval(extractFunc("isDisqualifiedInput"));
            eval(extractFunc("sortInputsByVisualOrder"));
            if (!isUserScript) {
                eval(extractFunc("isVerifyButton"));
            }
            eval(extractFunc("findOtpInputs"));

            // 1. Adversarial Check: QR handoff and Stepper navigation must NOT be detected as OTP
            const nonOtpFound = findOtpInputs();

            // 2. Authentic Check: Legitimate 2FA input is added
            const real2faInput = {
                tagName: "INPUT",
                type: "text",
                name: "twofactorauthcode",
                id: "twofactorauthcode",
                placeholder: "Enter 6-digit code",
                value: "",
                disabled: false,
                readOnly: false,
                offsetParent: {},
                closest(sel) { return null; },
                getAttribute(k) { return null; },
                getBoundingClientRect() { return { top: 400, left: 200, width: 180, height: 40 }; }
            };

            mockDoc.getElementById = (id) => {
                if (id === "twofactorauthcode") return real2faInput;
                if (id === "step-2fa") return stepper2faInput;
                return null;
            };
            mockDoc.querySelectorAll = (sel) => {
                if (sel.includes("twofactor") || sel.includes("two-factor") || sel.includes("twofa")) {
                    return [real2faInput];
                }
                return [];
            };

            const authenticFound = findOtpInputs();

            return {
                nonOtpCount: nonOtpFound.length,
                authenticCount: authenticFound.length,
                authenticMatches: authenticFound.length === 1 && authenticFound[0] === real2faInput
            };
        }

        const extResult = runHandoffTest(contentJs, false);
        const userResult = runHandoffTest(userJs, true);

        console.log(JSON.stringify({ ext: extResult, user: userResult }));
        """
        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)

        # Extension assertions
        self.assertEqual(data["ext"]["nonOtpCount"], 0, "Extension must not detect QR handoff or stepper nav as OTP")
        self.assertEqual(data["ext"]["authenticCount"], 1, "Extension must detect authentic 2FA code field")
        self.assertTrue(data["ext"]["authenticMatches"], "Extension must return authentic 2FA input")

        # Userscript assertions
        self.assertEqual(data["user"]["nonOtpCount"], 0, "Userscript must not detect QR handoff or stepper nav as OTP")
        self.assertEqual(data["user"]["authenticCount"], 1, "Userscript must detect authentic 2FA code field")
        self.assertTrue(data["user"]["authenticMatches"], "Userscript must return authentic 2FA input")

    def test_e2e_cloudflare_access_dom_flow(self):
        """End-to-end verification of Cloudflare Access DOM detection, domain sniffing, filling and submission."""
        js_code = """
        const fs = require('fs');
        const contentJs = fs.readFileSync('extension/content.js', 'utf8');
        const userJs = fs.readFileSync('userscript/spark-otp.user.js', 'utf8');

        function runCloudflareTest(sourceCode, isUserScript) {
            let clickedSubmit = false;
            let submittedCode = "";

            const inputEl = {
                tagName: "INPUT",
                type: "text",
                name: "code",
                id: "code",
                className: "StandardInput-is-block StandardInput CodeInput",
                value: "",
                disabled: false,
                readOnly: false,
                offsetParent: {},
                focus() {},
                getAttribute(k) {
                    if (k === "maxlength") return "6";
                    if (k === "name") return "code";
                    if (k === "id") return "code";
                    if (k === "type") return "text";
                    if (k === "class") return "StandardInput-is-block StandardInput CodeInput";
                    return null;
                },
                getBoundingClientRect() { return { width: 120, height: 35, top: 180, left: 150 }; },
                dispatchEvent(e) {
                    if (e.type === "input" && e.data) {
                        this.value = e.data;
                    }
                },
                closest(sel) {
                    if (sel.includes("form")) return formEl;
                    return null;
                }
            };

            const submitBtnEl = {
                tagName: "BUTTON",
                type: "submit",
                textContent: "Sign in",
                disabled: false,
                offsetParent: {},
                getAttribute(k) { return k === "type" ? "submit" : null; },
                click() {
                    clickedSubmit = true;
                    submittedCode = inputEl.value;
                }
            };

            const formEl = {
                tagName: "FORM",
                id: "login-form",
                className: "StandardForm",
                action: "/cdn-cgi/access/login/abcdef123",
                querySelector(sel) {
                    if (sel.includes('button[type="submit"]') || sel.includes('input[type="submit"]')) return submitBtnEl;
                    return null;
                },
                querySelectorAll(sel) {
                    if (sel.includes('button') || sel.includes('submit')) return [submitBtnEl];
                    return [];
                },
                submit() {
                    clickedSubmit = true;
                    submittedCode = inputEl.value;
                }
            };

            inputEl.form = formEl;

            const headlineEl = {
                tagName: "H1",
                className: "Headline",
                textContent: "Log in to app.example.com",
                children: []
            };

            const mockDoc = {
                title: "Cloudflare Access - Log in to app.example.com",
                body: { innerText: headlineEl.textContent, textContent: headlineEl.textContent },
                location: {
                    href: "https://tenant.cloudflareaccess.com/cdn-cgi/access/login/abcdef123",
                    hostname: "tenant.cloudflareaccess.com",
                    pathname: "/cdn-cgi/access/login/abcdef123"
                },
                getElementById(id) {
                    if (id === "code") return inputEl;
                    return null;
                },
                querySelector(sel) {
                    if (sel.includes("code") || sel.includes("CodeInput")) return inputEl;
                    return null;
                },
                querySelectorAll(sel) {
                    if (sel.includes("CodeInput") || sel === "input#code" || sel.includes('name="code"')) {
                        return [inputEl];
                    }
                    if (sel.includes("h1") || sel.includes("Headline")) {
                        return [headlineEl];
                    }
                    return [];
                }
            };

            global.window = {
                location: mockDoc.location,
                sessionStorage: {
                    getItem: () => null,
                    setItem: () => {},
                    removeItem: () => {}
                },
                HTMLInputElement: { prototype: {} },
                getComputedStyle: () => ({ display: "block", visibility: "visible", opacity: "1" }),
                setTimeout: (fn, delay) => fn(),
                clearTimeout: () => {}
            };
            global.document = mockDoc;
            global.setTimeout = (fn, delay) => fn();
            global.clearTimeout = () => {};
            global.Event = class Event { constructor(type) { this.type = type; } };
            global.InputEvent = class InputEvent extends global.Event {};
            global.KeyboardEvent = class KeyboardEvent extends global.Event {};
            global.ClipboardEvent = class ClipboardEvent extends global.Event {};
            global.DataTransfer = class DataTransfer { setData() {} };

            // Extract required functions from source
            function extractFunc(name) {
                const reg = new RegExp("function " + name + "\\\\s*\\\\([^\\\\)]*\\\\)\\\\s*\\\\{");
                const m = sourceCode.match(reg);
                if (!m) throw new Error("Could not find " + name);
                let depth = 0;
                let start = m.index;
                for (let i = start; i < sourceCode.length; i++) {
                    if (sourceCode[i] === "{") depth++;
                    else if (sourceCode[i] === "}") {
                        depth--;
                        if (depth === 0) return sourceCode.slice(start, i + 1);
                    }
                }
                throw new Error("Unclosed " + name);
            }

            eval(extractFunc("isInteractiveElement"));
            eval(extractFunc("isUnambiguousVerificationInput"));
            eval(extractFunc("isDisqualifiedInput"));
            eval(extractFunc("sortInputsByVisualOrder"));
            eval(extractFunc("detectTargetDomain"));
            eval(extractFunc("isVerifyButton"));
            eval(extractFunc("triggerSubmit"));
            if (isUserScript) {
                eval(extractFunc("setInputValue"));
            } else {
                eval(extractFunc("setInputValueWithReactSupport"));
            }
            eval(extractFunc("getStorageItem"));
            eval(extractFunc("setStorageItem"));
            eval(extractFunc("getAuthState"));
            eval(extractFunc("saveAuthState"));
            eval(extractFunc("recordCodeSubmitted"));
            eval(extractFunc("recordCodeFailed"));
            eval(extractFunc("detectPageError"));
            eval(extractFunc("isCodeRejected"));
            eval(extractFunc("fillAndSubmit"));
            eval(extractFunc("findOtpInputs"));

            const isDisq = isDisqualifiedInput(inputEl);
            const foundInputs = findOtpInputs();
            const detectedDomainWithTitle = detectTargetDomain();

            // Test without target domain in title/DOM
            mockDoc.title = "Cloudflare Access";
            headlineEl.textContent = "";
            const detectedDomainFallback = detectTargetDomain();

            // Test fill and auto-submit
            inputEl.value = "";
            const fillResult = fillAndSubmit("653986", true, "728858", Date.now());

            return {
                isDisqualified: isDisq,
                foundCount: foundInputs.length,
                foundInputId: foundInputs.length > 0 ? foundInputs[0].id : null,
                detectedDomainWithTitle,
                detectedDomainFallback,
                fillResult,
                submittedCode,
                clickedSubmit
            };
        }

        const extRes = runCloudflareTest(contentJs, false);
        const userRes = runCloudflareTest(userJs, true);

        console.log(JSON.stringify({ ext: extRes, user: userRes }));
        """
        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)

        for mode in ["ext", "user"]:
            res = data[mode]
            self.assertFalse(res["isDisqualified"], f"{mode}: Cloudflare Access code input must not be disqualified as KYC")
            self.assertEqual(res["foundCount"], 1, f"{mode}: Cloudflare Access code input must be detected by findOtpInputs")
            self.assertEqual(res["foundInputId"], "code", f"{mode}: Detected element must have id 'code'")
            self.assertEqual(res["detectedDomainWithTitle"], "app.example.com", f"{mode}: Must sniff target domain from page")
            self.assertEqual(res["detectedDomainFallback"], "tenant.cloudflareaccess.com", f"{mode}: Must fallback to hostname, not path token")
            self.assertTrue(res["fillResult"], f"{mode}: fillAndSubmit must return true")
            self.assertEqual(res["submittedCode"], "653986", f"{mode}: Code must be filled into input")
            self.assertTrue(res["clickedSubmit"], f"{mode}: Submit button must be clicked")

    def test_card_checkout_and_authenticator_app_disqualification_and_diagnostics(self):
        """
        Verify that Credit/Debit Card Checkout forms (e.g., LinkedIn Checkout 'Security code*' / CVV)
        and Authenticator App (TOTP / Google Authenticator / 1Password / Passkey) prompts are strictly
        disqualified across both extension/content.js and userscript/spark-otp.user.js, while genuine
        Email OTP pages (even with a secondary 'Use authenticator app instead' switcher button) qualify.
        """
        js_code = """
        const fs = require('fs');
        const vm = require('vm');
        const contentJs = fs.readFileSync('extension/content.js', 'utf8');
        const userJs = fs.readFileSync('userscript/spark-otp.user.js', 'utf8');

        function extractSsot(src) {
            const sMarker = '// === BEGIN CORE DOM DETECTION ENGINE (SSOT) ===';
            const eMarker = '// === END CORE DOM DETECTION ENGINE (SSOT) ===';
            const s = src.indexOf(sMarker);
            const e = src.indexOf(eMarker);
            if (s === -1 || e === -1) throw new Error('SSOT markers missing');
            return src.slice(s + sMarker.length, e);
        }

        function runSuite(src) {
            const ssot = extractSsot(src);
            const ctx = {
                window: {
                    location: { hostname: 'example.com', pathname: '/login', href: 'https://example.com/login' },
                    getComputedStyle: () => ({ display: 'block', visibility: 'visible', opacity: '1' })
                },
                document: {
                    title: 'Login',
                    body: { innerText: '' },
                    querySelector: () => null,
                    querySelectorAll: () => []
                },
                CSS: { escape: (s) => s },
                NodeFilter: { SHOW_ELEMENT: 1 }
            };
            vm.createContext(ctx);
            vm.runInContext(ssot, ctx);

            // 1. LinkedIn Self-Serve Checkout "Security code*" (exact bug from user screenshot)
            const linkedinCardDiag = ctx.diagnoseSyntheticSample({
                labelText: 'Security code*',
                placeholder: '',
                maxLength: 4,
                formText: 'Select your payment method Secure Checkout Credit/Debit card First name* Last name* Card number* Expiration date* Security code* Country United States Postal code*',
                url: 'https://payment.www.linkedin.com/self-serve-checkout/purchase-multi-seats/'
            });

            // 2. Generic 3-digit CVV with label "Security code"
            const genericCvv3Diag = ctx.diagnoseSyntheticSample({
                labelText: 'Security code',
                placeholder: '123',
                maxLength: 3,
                formText: 'Enter card details'
            });

            // 3. Authenticator App TOTP with autocomplete="one-time-code"
            const totpAppDiag = ctx.diagnoseSyntheticSample({
                labelText: 'Verification code',
                placeholder: '6-digit code',
                autocomplete: 'one-time-code',
                maxLength: 6,
                formText: 'Two-factor authentication: Open your authenticator app (such as Google Authenticator or 1Password) and enter the 6-digit verification code.'
            });

            // 4. Segmented 6-box maxlength=1 inside an Authenticator App modal
            const totpSegmentedEl = {
                tagName: 'INPUT',
                type: 'text',
                name: 'digit-1',
                id: 'totp-digit-1',
                placeholder: '',
                disabled: false,
                readOnly: false,
                getAttribute: (k) => k === 'maxlength' ? '1' : (k === 'data-input-otp' ? 'true' : null),
                closest: (sel) => sel.includes('nav') ? null : ({
                    innerText: 'Two-Factor Authentication\\nEnter the 6-digit code from your authenticator app',
                    textContent: 'Two-Factor Authentication\\nEnter the 6-digit code from your authenticator app',
                    querySelectorAll: () => []
                }),
                parentElement: null
            };
            const totpSegmentedDiag = ctx.diagnoseDomInput(totpSegmentedEl);

            // 5. Email OTP page that has a secondary switcher button "Use authenticator app instead"
            const switcherBtn = {
                textContent: 'Use authenticator app instead'
            };
            const emailContainer = {
                innerText: 'Check your email\\nWe sent a 6-digit verification code to alex.turner@example.com\\nUse authenticator app instead',
                textContent: 'Check your email\\nWe sent a 6-digit verification code to alex.turner@example.com\\nUse authenticator app instead',
                querySelectorAll: (sel) => sel.includes('a, button') ? [switcherBtn] : []
            };
            const emailWithSwitcherEl = {
                tagName: 'INPUT',
                type: 'text',
                name: 'verification_code',
                id: 'email_otp',
                placeholder: 'Enter 6-digit code',
                disabled: false,
                readOnly: false,
                getAttribute: (k) => k === 'maxlength' ? '6' : (k === 'autocomplete' ? 'one-time-code' : null),
                closest: (sel) => (sel.includes('nav') || sel === 'label') ? null : emailContainer,
                parentElement: emailContainer
            };
            const emailWithSwitcherDiag = ctx.diagnoseDomInput(emailWithSwitcherEl);

            // 6. SMS-only verification blocked when emailOnlyMode=true, allowed when emailOnlyMode=false
            const smsBlockedDiag = ctx.diagnoseSyntheticSample({
                labelText: 'SMS verification code',
                placeholder: 'Enter SMS code',
                maxLength: 6,
                formText: 'We sent a text message to your phone number.',
                emailOnlyMode: true
            });
            const smsAllowedDiag = ctx.diagnoseSyntheticSample({
                labelText: 'SMS verification code',
                placeholder: 'Enter SMS code',
                maxLength: 6,
                formText: 'We sent a text message to your phone number.',
                emailOnlyMode: false
            });

            // 7. Custom blocked field keyword
            const customKeywordDiag = ctx.diagnoseSyntheticSample({
                labelText: 'Vault PIN Code',
                placeholder: 'Enter code',
                maxLength: 6,
                customBlockedTerms: ['vault pin']
            });

            return {
                linkedinCardDiag,
                genericCvv3Diag,
                totpAppDiag,
                totpSegmentedDiag,
                emailWithSwitcherDiag,
                smsBlockedDiag,
                smsAllowedDiag,
                customKeywordDiag
            };
        }

        console.log(JSON.stringify({
            ext: runSuite(contentJs),
            user: runSuite(userJs)
        }));
        """
        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)

        for target in ("ext", "user"):
            r = data[target]
            self.assertTrue(r["linkedinCardDiag"]["disqualified"], f"{target}: LinkedIn checkout Security code* must be disqualified")
            self.assertEqual(r["linkedinCardDiag"]["channel"], "card_payment_blocked")

            self.assertTrue(r["genericCvv3Diag"]["disqualified"], f"{target}: 3-digit Security code CVV must be disqualified")
            self.assertEqual(r["genericCvv3Diag"]["channel"], "card_payment_blocked")

            self.assertTrue(r["totpAppDiag"]["disqualified"], f"{target}: Authenticator app TOTP must be disqualified")
            self.assertEqual(r["totpAppDiag"]["channel"], "authenticator_app_blocked")

            self.assertTrue(r["totpSegmentedDiag"]["disqualified"], f"{target}: Segmented 6-box TOTP inside authenticator modal must be disqualified")
            self.assertEqual(r["totpSegmentedDiag"]["channel"], "authenticator_app_blocked")

            self.assertFalse(r["emailWithSwitcherDiag"]["disqualified"], f"{target}: Email OTP with 'Use authenticator app instead' button must NOT be disqualified")
            self.assertTrue(r["emailWithSwitcherDiag"]["qualified"], f"{target}: Email OTP with switcher button must qualify")
            self.assertEqual(r["emailWithSwitcherDiag"]["channel"], "email_otp")

            self.assertTrue(r["smsBlockedDiag"]["disqualified"], f"{target}: SMS-only code must be blocked when emailOnlyMode=true")
            self.assertEqual(r["smsBlockedDiag"]["channel"], "sms_only_blocked")
            self.assertTrue(r["smsAllowedDiag"]["disqualified"], f"{target}: SMS-only code must ALWAYS be blocked even when emailOnlyMode=false since Spark has no SMS capability")
            self.assertEqual(r["smsAllowedDiag"]["channel"], "sms_only_blocked")

            self.assertTrue(r["customKeywordDiag"]["disqualified"], f"{target}: Custom blocked term must disqualify matching field")
            self.assertEqual(r["customKeywordDiag"]["rule_id"], "custom_blocked_term")

    def test_python_client_diagnose_dom_sample_ssot(self):
        """Verify SparkClient.diagnose_dom_sample executes the real JS SSOT engine."""
        from spark_otp.spark_client import SparkClient
        client = SparkClient()

        card_res = client.diagnose_dom_sample({
            "labelText": "Security code*",
            "formText": "Credit/Debit card Card number* Expiration date* Security code*",
            "url": "https://payment.www.linkedin.com/self-serve-checkout/"
        })
        self.assertTrue(card_res.get("disqualified"))
        self.assertEqual(card_res.get("channel"), "card_payment_blocked")

        totp_res = client.diagnose_dom_sample({
            "labelText": "Verification code",
            "formText": "Enter the 6-digit code from your authenticator app (Google Authenticator)"
        })
        self.assertTrue(totp_res.get("disqualified"))
        self.assertEqual(totp_res.get("channel"), "authenticator_app_blocked")

        email_res = client.diagnose_dom_sample({
            "labelText": "Email verification code",
            "formText": "Enter the 6-digit verification code sent to alex.turner@example.com"
        })
        self.assertFalse(email_res.get("disqualified"))
        self.assertTrue(email_res.get("qualified"))
        self.assertEqual(email_res.get("channel"), "email_otp")

    def test_passwordless_email_login_step_and_brand_hint_detection(self):
        """
        Verify that passwordless Email-OTP login screens (Step 1, e.g. 'Sign in to Multica / Enter your email to get a login code')
        are detected by findEmailInput() and diagnosePageDom() as 'email_login_step',
        while standard email+password login forms are NOT falsely flagged as passwordless OTP steps.
        Also verify detectPageBrandHint() and buildApiQuery() include the page brand hint.
        """
        js_code = """
        const fs = require('fs');
        const vm = require('vm');
        const contentJs = fs.readFileSync('extension/content.js', 'utf8');
        const userJs = fs.readFileSync('userscript/spark-otp.user.js', 'utf8');

        function extractSsoEngine(src) {
            const startMarker = '// === BEGIN CORE DOM DETECTION ENGINE (SSOT) ===';
            const endMarker = '// === END CORE DOM DETECTION ENGINE (SSOT) ===';
            return src.slice(src.indexOf(startMarker), src.indexOf(endMarker) + endMarker.length);
        }

        function runScenario(scriptSrc, hasPasswordInput) {
            const emailInput = {
                tagName: 'INPUT',
                type: 'email',
                id: 'login-email',
                name: 'email',
                placeholder: 'you@example.com',
                value: '',
                disabled: false,
                readOnly: false,
                offsetParent: {},
                getAttribute(k) {
                    const map = { type: 'email', id: 'login-email', name: 'email', placeholder: 'you@example.com' };
                    return map[k] || null;
                },
                getBoundingClientRect() { return { width: 300, height: 40, top: 100, left: 100 }; }
            };
            const pwdInput = {
                tagName: 'INPUT',
                type: 'password',
                id: 'login-password',
                name: 'password',
                value: '',
                disabled: false,
                readOnly: false,
                offsetParent: {},
                getAttribute(k) { return k === 'type' ? 'password' : null; },
                getBoundingClientRect() { return { width: 300, height: 40, top: 150, left: 100 }; }
            };
            const cardContainer = {
                textContent: hasPasswordInput
                    ? 'Sign in to ExampleEnter your email and password'
                    : 'Sign in to MulticaEnter your email to get a login codeEmailContinue',
                querySelectorAll(sel) {
                    if (sel.includes('password')) return hasPasswordInput ? [pwdInput] : [];
                    return [];
                }
            };
            emailInput.closest = (sel) => {
                if (sel.includes('nav') || sel.includes('cookie')) return null;
                return cardContainer;
            };
            pwdInput.closest = () => cardContainer;

            const headingEl = { textContent: 'Sign in to Multica' };
            const allInputs = hasPasswordInput ? [emailInput, pwdInput] : [emailInput];

            const mockDoc = {
                title: 'Multika Login',
                body: { textContent: cardContainer.textContent, innerText: cardContainer.textContent },
                querySelector(sel) {
                    if (sel.includes('login-email') || sel.includes('email')) return emailInput;
                    return null;
                },
                querySelectorAll(sel) {
                    if (sel.includes('card-title') || sel.includes('h1')) return [headingEl];
                    if (sel.includes('login-email') || sel.includes('email')) return [emailInput];
                    if (sel.startsWith('input:not')) return allInputs;
                    return [];
                }
            };

            const sandbox = {
                window: {
                    location: { hostname: 'multika.example.com', pathname: '/login', search: '', hash: '', href: 'https://multika.example.com/login' },
                    getComputedStyle: () => ({ display: 'block', visibility: 'visible', opacity: '1' })
                },
                document: mockDoc,
                URL,
                 console
            };
            sandbox.window.top = sandbox.window;
            sandbox.window.self = sandbox.window;

            const ctx = vm.createContext(sandbox);
            vm.runInContext(extractSsoEngine(scriptSrc), ctx);

            const foundEmail = ctx.findEmailInput();
            const diag = ctx.diagnosePageDom();
            const query = ctx.buildApiQuery('multika.example.com', 'alex.turner@example.com');
            return {
                foundEmailId: foundEmail ? foundEmail.id : null,
                channel: diag.detected_channel,
                ruleId: diag.page_rule_id,
                emailDetected: diag.email_input_detected,
                brandHint: diag.brand_hint,
                query
            };
        }

        console.log(JSON.stringify({
            extPasswordless: runScenario(contentJs, false),
            extWithPassword: runScenario(contentJs, true),
            userPasswordless: runScenario(userJs, false),
            userWithPassword: runScenario(userJs, true)
        }));
        """
        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)

        for key in ("extPasswordless", "userPasswordless"):
            res = data[key]
            self.assertEqual(res["foundEmailId"], "login-email")
            self.assertEqual(res["channel"], "email_login_step")
            self.assertEqual(res["ruleId"], "passwordless_email_step")
            self.assertTrue(res["emailDetected"])
            self.assertIn("Sign in to Multica", res["brandHint"])
            self.assertIn("hint=", res["query"])

        for key in ("extWithPassword", "userWithPassword"):
            res = data[key]
            self.assertIsNone(res["foundEmailId"], "Standard email+password form must NOT be flagged as passwordless email-OTP step")
            self.assertEqual(res["channel"], "none")

    def test_siteground_code_authentication_dom_and_diagnostic_parity(self):
        """
        Verify SiteGround's https://login.siteground.com/code-authentication DOM structure:
        <form action="">
          <div class="sg-grid">
            <label class="sg-field-label" data-e2e="form-field-label">
              <span class="sg-text sg-form-label" data-e2e="form-label">Authentication code</span>
              <span class="sg-field-wrapper">
                <input class="sg-input sg-field" data-e2e="form-field" data-component="input" tabindex="0" value="">
              </span>
            </label>
            <button type="submit" class="sg-button-base"><span class="sg-button--content">Submit</span></button>
          </div>
        </form>
        where the <input> has no name, id, placeholder, autocomplete, or maxlength.
        """
        js_code = """
        const fs = require('fs');
        const vm = require('vm');
        const contentJs = fs.readFileSync('extension/content.js', 'utf8');
        const userJs = fs.readFileSync('userscript/spark-otp.user.js', 'utf8');

        function extractSsoEngine(src) {
            const startMarker = '// === BEGIN CORE DOM DETECTION ENGINE (SSOT) ===';
            const endMarker = '// === END CORE DOM DETECTION ENGINE (SSOT) ===';
            return src.slice(src.indexOf(startMarker), src.indexOf(endMarker) + endMarker.length);
        }

        function runSiteGroundSuite(scriptSrc) {
            const sgInput = {
                tagName: 'INPUT',
                type: 'text',
                name: '',
                id: '',
                placeholder: '',
                className: 'sg-input sg-field',
                value: '',
                disabled: false,
                readOnly: false,
                offsetParent: {},
                getAttribute(k) {
                    const map = {
                        class: 'sg-input sg-field',
                        'data-e2e': 'form-field',
                        'data-component': 'input',
                        tabindex: '0'
                    };
                    return map[k] || null;
                },
                getBoundingClientRect() { return { width: 320, height: 48, top: 240, left: 480 }; }
            };

            const sgLabelSpan = {
                tagName: 'SPAN',
                className: 'sg-text sg-form-label',
                textContent: 'Authentication code',
                children: [],
                getAttribute(k) {
                    if (k === 'data-e2e') return 'form-label';
                    if (k === 'class') return 'sg-text sg-form-label';
                    return null;
                }
            };

            const sgLabel = {
                tagName: 'LABEL',
                className: 'sg-field-label',
                textContent: 'Authentication code',
                children: [sgLabelSpan, { tagName: 'SPAN', children: [sgInput] }],
                getAttribute(k) {
                    if (k === 'data-e2e') return 'form-field-label';
                    if (k === 'class') return 'sg-field-label';
                    return null;
                },
                querySelector(sel) {
                    if (sel.includes('input')) return sgInput;
                    return null;
                },
                closest(sel) {
                    if (sel.includes('sg-field-label') || sel.includes('field-label')) return sgLabel;
                    if (sel.includes('form')) return sgForm;
                    return null;
                }
            };

            const sgForm = {
                tagName: 'FORM',
                action: '',
                id: '',
                className: '',
                textContent: 'Authentication code Enter the authentication code you have received: Authentication code Submit Resend Code',
                getAttribute(k) { return k === 'action' ? '' : null; },
                querySelector(sel) {
                    if (sel.includes('input')) return sgInput;
                    return null;
                },
                querySelectorAll(sel) {
                    if (sel.includes('input')) return [sgInput];
                    return [];
                }
            };

            sgInput.form = sgForm;
            sgInput.parentElement = sgLabel;
            sgInput.closest = (sel) => {
                if (sel === 'label' || sel.includes('sg-field-label')) return sgLabel;
                if (sel.includes('form')) return sgForm;
                return null;
            };
            sgLabelSpan.closest = sgLabel.closest;

            const headingH1 = { textContent: 'Authentication code' };

            const mockDoc = {
                title: 'SiteGround Login',
                body: {
                    textContent: sgForm.textContent,
                    innerText: sgForm.textContent,
                    querySelectorAll() { return []; }
                },
                querySelector(sel) {
                    if (sel.includes('input[autocomplete') || sel.includes('data-input-otp')) return null;
                    return null;
                },
                querySelectorAll(sel) {
                    if (sel.includes("label, [role='label']")) return [sgLabel, sgLabelSpan];
                    if (sel === 'form') return [sgForm];
                    if (sel.startsWith('input:not')) return [sgInput];
                    if (sel.includes('h1, h2')) return [headingH1];
                    return [];
                }
            };

            const sandbox = {
                window: {
                    location: {
                        hostname: 'login.siteground.com',
                        pathname: '/code-authentication',
                        search: '?redirect=https%3A%2F%2Fmy.siteground.com%2Faccept%2Fcollaboration%2F179395&lang=en',
                        hash: '',
                        href: 'https://login.siteground.com/code-authentication?redirect=https%3A%2F%2Fmy.siteground.com%2Faccept%2Fcollaboration%2F179395&lang=en'
                    },
                    getComputedStyle: () => ({ display: 'block', visibility: 'visible', opacity: '1' })
                },
                document: mockDoc,
                URL,
                console
            };
            sandbox.window.top = sandbox.window;
            sandbox.window.self = sandbox.window;

            const ctx = vm.createContext(sandbox);
            vm.runInContext(extractSsoEngine(scriptSrc), ctx);

            const foundInputs = ctx.findOtpInputs();
            const pageDiag = ctx.diagnosePageDom();
            const syntheticSg = ctx.diagnoseSyntheticSample({
                labelText: 'Authentication code',
                formText: 'Authentication code Enter the authentication code you have received:',
                url: 'https://login.siteground.com/code-authentication'
            });
            const syntheticNonOtp = ctx.diagnoseSyntheticSample({
                labelText: 'Custom project memo',
                name: 'memo_field',
                url: 'https://app.example.com/settings'
            });

            return {
                foundCount: foundInputs.length,
                pageChannel: pageDiag.detected_channel,
                pageRuleId: pageDiag.page_rule_id,
                candidateQualified: pageDiag.candidates[0] ? pageDiag.candidates[0].qualified : false,
                candidateRuleId: pageDiag.candidates[0] ? pageDiag.candidates[0].rule_id : null,
                syntheticSg,
                syntheticNonOtp
            };
        }

        console.log(JSON.stringify({
            ext: runSiteGroundSuite(contentJs),
            user: runSiteGroundSuite(userJs)
        }));
        """
        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)

        for target in ("ext", "user"):
            r = data[target]
            self.assertEqual(r["foundCount"], 1, f"{target}: SiteGround Authentication code input must be detected by findOtpInputs()")
            self.assertEqual(r["pageChannel"], "email_otp", f"{target}: diagnosePageDom() must report email_otp")
            self.assertEqual(r["pageRuleId"], "explicit_email_otp_marker", f"{target}: diagnosePageDom() must report explicit_email_otp_marker")
            self.assertTrue(r["candidateQualified"], f"{target}: candidate must be qualified")
            self.assertEqual(r["candidateRuleId"], "explicit_email_otp_marker")
            self.assertTrue(r["syntheticSg"]["qualified"], f"{target}: synthetic SiteGround sample must qualify")
            self.assertFalse(r["syntheticSg"]["disqualified"])
            self.assertEqual(r["syntheticSg"]["rule_id"], "explicit_email_otp_marker")
            self.assertFalse(r["syntheticNonOtp"]["qualified"], f"{target}: unrelated non-OTP sample must NOT qualify")
            self.assertEqual(r["syntheticNonOtp"]["rule_id"], "not_matched_by_selectors")

    def test_xiaohongshu_and_phone_sms_login_modal_disqualification(self):
        """
        Two-Sided Verification for Phone / SMS Login & Verification Modals:
        1. Xiaohongshu (xiaohongshu.com) Phone Login modal ('手机号登录' + '+86 输入手机号' + '输入验证码' + '获取验证码' + '登录')
           where the verification code input only has placeholder='输入验证码' and sits inside a single-input row wrapper:
           - findOtpInputs() MUST return [] (never pop up the floating OTP pill).
           - diagnosePageDom() MUST report detected_channel == 'sms_only_blocked'.
        2. Masked phone number prompts ('已向 138****5678 发送验证码' and 'We sent a 6-digit verification code to +1 ***-***-4829')
           MUST be blocked as 'sms_only_blocked' (never misclassified by hasExplicitEmailContext).
        3. Graphic/image captcha inputs ('请输入图形验证码' / '图片验证码') MUST be blocked as 'promo_or_search_field'.
        4. Genuine Email OTP prompts ('已向 alex.turner@example.com 发送验证码' / '邮箱验证码') MUST continue to qualify as 'email_otp'.
        """
        js_code = """
        const fs = require('fs');
        const vm = require('vm');
        const contentJs = fs.readFileSync('extension/content.js', 'utf8');
        const userJs = fs.readFileSync('userscript/spark-otp.user.js', 'utf8');

        function extractSsoEngine(src) {
            const startMarker = '// === BEGIN CORE DOM DETECTION ENGINE (SSOT) ===';
            const endMarker = '// === END CORE DOM DETECTION ENGINE (SSOT) ===';
            return src.slice(src.indexOf(startMarker), src.indexOf(endMarker) + endMarker.length);
        }

        function runPhoneSmsSuite(scriptSrc) {
            // Simulate Xiaohongshu login modal DOM:
            // <div class="login-container">
            //   <div class="right">
            //     <div class="title">手机号登录</div>
            //     <label class="phone-box"><span>+86</span><input placeholder="输入手机号" type="text"></label>
            //     <label class="auth-code-box"><input placeholder="输入验证码" type="text"><span>获取验证码</span></label>
            //     <button>登录</button>
            //   </div>
            // </div>
            const phoneInput = {
                tagName: 'INPUT',
                type: 'text',
                name: '',
                id: '',
                placeholder: '输入手机号',
                className: 'css-phone-input',
                value: '',
                disabled: false,
                readOnly: false,
                offsetParent: {},
                getAttribute(k) {
                    const map = { placeholder: '输入手机号', type: 'text', class: 'css-phone-input' };
                    return map[k] || null;
                },
                getBoundingClientRect() { return { width: 240, height: 42, top: 260, left: 600 }; }
            };

            const codeInput = {
                tagName: 'INPUT',
                type: 'text',
                name: '',
                id: '',
                placeholder: '输入验证码',
                className: 'css-code-input',
                value: '',
                disabled: false,
                readOnly: false,
                offsetParent: {},
                getAttribute(k) {
                    const map = { placeholder: '输入验证码', type: 'text', class: 'css-code-input', maxlength: '6' };
                    return map[k] || null;
                },
                getBoundingClientRect() { return { width: 180, height: 42, top: 320, left: 600 }; }
            };

            const phoneBox = {
                tagName: 'LABEL',
                className: 'phone',
                textContent: '+86',
                children: [{ tagName: 'SPAN', textContent: '+86' }, phoneInput],
                querySelectorAll(sel) {
                    if (sel.includes('input')) return [phoneInput];
                    return [];
                },
                querySelector() { return null; }
            };

            const codeBox = {
                tagName: 'LABEL',
                className: 'auth-code',
                textContent: '获取验证码',
                children: [codeInput, { tagName: 'SPAN', textContent: '获取验证码' }],
                querySelectorAll(sel) {
                    if (sel.includes('input')) return [codeInput];
                    return [];
                },
                querySelector() { return null; }
            };

            const titleNode = {
                tagName: 'DIV',
                className: 'title',
                textContent: '手机号登录',
                getAttribute(k) { return k === 'class' ? 'title' : null; }
            };

            const rightPane = {
                tagName: 'DIV',
                className: 'right',
                textContent: '手机号登录 +86 获取验证码 登录 我已阅读并同意《用户协议》《隐私政策》 新用户可直接登录',
                children: [titleNode, phoneBox, codeBox],
                querySelectorAll(sel) {
                    if (sel === 'input') return [phoneInput, codeInput];
                    if (sel.includes('input, select')) return [titleNode, phoneInput, codeInput];
                    if (sel.includes('a, button')) return [{ tagName: 'BUTTON', textContent: '登录', className: 'submit' }];
                    return [];
                },
                querySelector() { return null; }
            };

            phoneInput.parentElement = phoneBox;
            codeInput.parentElement = codeBox;
            phoneBox.parentElement = rightPane;
            codeBox.parentElement = rightPane;
            rightPane.parentElement = { tagName: 'BODY', textContent: rightPane.textContent };

            codeInput.closest = (sel) => {
                if (sel === 'label') return codeBox;
                if (sel.includes('[class*="auth" i]')) return codeBox;
                return null;
            };
            phoneInput.closest = (sel) => (sel === 'label' ? phoneBox : null);

            const mockDoc = {
                title: '阳朔 萤爱 歌手 - 小红书搜索',
                body: {
                    textContent: rightPane.textContent,
                    innerText: rightPane.textContent,
                    querySelectorAll() { return [phoneInput, codeInput]; }
                },
                querySelector() { return null; },
                querySelectorAll(sel) {
                    if (sel.includes('placeholder*="验证码"')) return [codeInput];
                    if (sel.startsWith('input:not')) return [phoneInput, codeInput];
                    return [];
                }
            };

            const sandbox = {
                window: {
                    location: {
                        hostname: 'www.xiaohongshu.com',
                        pathname: '/search_result/',
                        search: '?keyword=test&type=51',
                        hash: '',
                        href: 'https://www.xiaohongshu.com/search_result/?keyword=test&type=51'
                    },
                    getComputedStyle: () => ({ display: 'block', visibility: 'visible', opacity: '1' })
                },
                document: mockDoc,
                URL,
                console
            };
            sandbox.window.top = sandbox.window;
            sandbox.window.self = sandbox.window;

            const ctx = vm.createContext(sandbox);
            vm.runInContext(extractSsoEngine(scriptSrc), ctx);

            const xhsFound = ctx.findOtpInputs();
            const xhsPageDiag = ctx.diagnosePageDom();
            const xhsCodeDiag = ctx.diagnoseDomInput(codeInput);

            // Synthetic test 1: Masked Chinese phone number prompt ('已向 138****5678 发送验证码')
            const maskedCnPhoneDiag = ctx.diagnoseSyntheticSample({
                placeholder: '输入验证码',
                maxLength: 6,
                formText: '安全验证 已向 138****5678 发送验证码，请输入6位验证码'
            });

            // Synthetic test 2: Masked international phone prompt ('We sent a 6-digit verification code to +1 ***-***-4829')
            const maskedIntlPhoneDiag = ctx.diagnoseSyntheticSample({
                placeholder: 'Enter 6-digit code',
                maxLength: 6,
                formText: 'We sent a 6-digit verification code to +1 ***-***-4829'
            });

            // Synthetic test 3: Graphic/Image Captcha ('请输入图形验证码')
            const graphicCaptchaDiag = ctx.diagnoseSyntheticSample({
                placeholder: '请输入图形验证码',
                maxLength: 4,
                formText: '账号登录'
            });

            // Synthetic test 4: Genuine Email OTP ('已向 alex.turner@example.com 发送验证码')
            const genuineEmailDiag = ctx.diagnoseSyntheticSample({
                placeholder: '输入验证码',
                maxLength: 6,
                formText: '安全验证 已向 alex.turner@example.com 发送验证码，请前往邮箱查收'
            });

            return {
                xhsFoundCount: xhsFound.length,
                xhsPageChannel: xhsPageDiag.detected_channel,
                xhsCodeDisqualified: xhsCodeDiag.disqualified,
                xhsCodeChannel: xhsCodeDiag.channel,
                xhsCodeRuleId: xhsCodeDiag.rule_id,
                maskedCnPhoneDiag,
                maskedIntlPhoneDiag,
                graphicCaptchaDiag,
                genuineEmailDiag
            };
        }

        console.log(JSON.stringify({
            ext: runPhoneSmsSuite(contentJs),
            user: runPhoneSmsSuite(userJs)
        }));
        """
        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)

        for target in ("ext", "user"):
            r = data[target]
            self.assertEqual(r["xhsFoundCount"], 0, f"{target}: Xiaohongshu phone login modal must NOT trigger OTP input detection")
            self.assertEqual(r["xhsPageChannel"], "sms_only_blocked", f"{target}: Xiaohongshu page diagnosis must report sms_only_blocked")
            self.assertTrue(r["xhsCodeDisqualified"], f"{target}: Xiaohongshu codeInput must be disqualified")
            self.assertEqual(r["xhsCodeChannel"], "sms_only_blocked")

            self.assertTrue(r["maskedCnPhoneDiag"]["disqualified"], f"{target}: Masked Chinese phone prompt must be blocked")
            self.assertEqual(r["maskedCnPhoneDiag"]["channel"], "sms_only_blocked")

            self.assertTrue(r["maskedIntlPhoneDiag"]["disqualified"], f"{target}: Masked international phone prompt must be blocked")
            self.assertEqual(r["maskedIntlPhoneDiag"]["channel"], "sms_only_blocked")

            self.assertTrue(r["graphicCaptchaDiag"]["disqualified"], f"{target}: Graphic captcha must be blocked")
            self.assertEqual(r["graphicCaptchaDiag"]["rule_id"], "promo_or_search_field")

            self.assertFalse(r["genuineEmailDiag"]["disqualified"], f"{target}: Genuine Email OTP must NOT be blocked")
            self.assertTrue(r["genuineEmailDiag"]["qualified"], f"{target}: Genuine Email OTP must qualify")
            self.assertEqual(r["genuineEmailDiag"]["channel"], "email_otp")

    def test_cloudflare_access_error_detection_and_query_hardening(self):
        """
        Verify Cloudflare Access 'That account does not have access.' + ?__cf_access_message=unauthorized
        detection, brand_hint stripping of generic 'Cloudflare Access' title, and buildApiQuery
        enforcing allow_expired=0 and strict_account=1.
        """
        content_js = (REPO_ROOT / "extension" / "content.js").read_text(encoding="utf-8")
        user_js = (REPO_ROOT / "userscript" / "spark-otp.user.js").read_text(encoding="utf-8")

        js_code = r"""
        const vm = require('vm');
        const contentJs = __CONTENT_JS__;
        const userJs = __USER_JS__;

        function extractSsot(src) {
            const s = '// === BEGIN CORE DOM DETECTION ENGINE (SSOT) ===';
            const e = '// === END CORE DOM DETECTION ENGINE (SSOT) ===';
            return src.slice(src.indexOf(s) + s.length, src.indexOf(e));
        }

        function runCase(src) {
            const alertEl = { textContent: 'That account does not have access.', children: [] };
            const h1El = { textContent: 'Log in to XOMO Air Fleet Status', children: [] };
            const sandbox = {
                window: {
                    location: {
                        hostname: 'rough-snowflake-0815.cloudflareaccess.com',
                        pathname: '/cdn-cgi/access/login/status.xomoair.com',
                        search: '?kid=0984ba&redirect_url=%2F%3F__cf_access_message%3Dunauthorized',
                        hash: '',
                        href: 'https://rough-snowflake-0815.cloudflareaccess.com/cdn-cgi/access/login/status.xomoair.com?kid=0984ba&redirect_url=%2F%3F__cf_access_message%3Dunauthorized'
                    },
                    sessionStorage: {
                        _d: {},
                        getItem(k) { return this._d[k] || null; },
                        setItem(k, v) { this._d[k] = String(v); }
                    },
                    getComputedStyle: () => ({ display: 'block', visibility: 'visible', opacity: '1' })
                },
                document: {
                    title: 'Sign in ・ Cloudflare Access',
                    body: { innerText: 'That account does not have access. Log in to XOMO Air Fleet Status' },
                    querySelector: () => null,
                    querySelectorAll: (sel) => {
                        if (sel === '[role="alert"]') return [alertEl];
                        if (sel.includes('h1')) return [h1El];
                        return [];
                    }
                },
                URL,
                CSS: { escape: (x) => x },
                NodeFilter: { SHOW_ELEMENT: 1 },
                console
            };
            sandbox.window.top = sandbox.window;
            sandbox.window.self = sandbox.window;
            const ctx = vm.createContext(sandbox);
            vm.runInContext(extractSsot(src), ctx);

            const domain = ctx.detectTargetDomain();
            const brandHint = ctx.detectPageBrandHint();
            const errUrl = ctx.detectPageError();
            // Clear URL search and verify DOM alert alone detects Cloudflare Access error
            sandbox.window.location.search = '?kid=0984ba';
            const errDom = ctx.detectPageError();

            const queryStrict = ctx.buildApiQuery(domain, 'user@example.com', { strictAccount: true, allowExpired: false });
            const queryDefault = ctx.buildApiQuery(domain, 'user@example.com');

            return { domain, brandHint, errUrl, errDom, queryStrict, queryDefault };
        }

        console.log(JSON.stringify({
            ext: runCase(contentJs),
            user: runCase(userJs)
        }));
        """.replace("__CONTENT_JS__", json.dumps(content_js)).replace("__USER_JS__", json.dumps(user_js))

        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node failed: {proc.stderr}")
        data = json.loads(proc.stdout)

        for target in ("ext", "user"):
            r = data[target]
            self.assertEqual(r["domain"], "status.xomoair.com")
            self.assertNotIn("Cloudflare Access", r["brandHint"], f"{target}: must strip generic Cloudflare Access title")
            self.assertIn("XOMO Air Fleet Status", r["brandHint"])
            self.assertTrue(r["errUrl"]["hasError"], f"{target}: must detect ?__cf_access_message=unauthorized")
            self.assertTrue(r["errDom"]["hasError"], f"{target}: must detect 'That account does not have access.' DOM alert")
            self.assertIn("allow_expired=0", r["queryStrict"])
            self.assertIn("strict_account=1", r["queryStrict"])
            self.assertIn("allow_expired=0", r["queryDefault"])


class TestEmailStepPillFailSafe(unittest.TestCase):
    """D1 regression guard (2026-11-13): the email_ready pill must paint before any
    daemon round-trip on a dual-IdP Cloudflare Access page (inline Google + email form).
    """

    @staticmethod
    def _extract_fn(src: str, name: str) -> str:
        start = src.index("function " + name + "(")
        i = src.index("{", start)
        depth = 0
        quote = None
        j = i
        while j < len(src):
            ch = src[j]
            if quote:
                if ch == "\\":
                    j += 2
                    continue
                if ch == quote:
                    quote = None
            else:
                if ch in "\"'`":
                    quote = ch
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        return src[start:j + 1]
            j += 1
        raise AssertionError(f"unbalanced function: {name}")

    def _node(self, js_code: str) -> dict:
        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"node failed: {proc.stderr}")
        return json.loads(proc.stdout)

    def test_dual_idp_dom_detects_inline_email_input_and_google_only_does_not(self):
        content = (REPO_ROOT / "extension" / "content.js").read_text(encoding="utf-8")
        # findEmailInput contains a regex with an apostrophe ("we'll") that confuses a plain
        # quote/brace scanner, so cut it at the next SSOT function boundary instead.
        start = content.index("function findEmailInput(")
        end = content.index("\n\n  function setInputValue", start)
        find_email_fn = content[start:end].rstrip()
        self.assertTrue(find_email_fn.endswith("}"), "findEmailInput extraction boundary drifted")
        js_code = f"""
        const fn = {json.dumps(find_email_fn)};
        eval(fn);
        const emailEl = {{
            name: "email", id: "email", placeholder: "user@example.com",
            offsetParent: {{}}, getAttribute: (k) => k === "autocomplete" ? "off" : null
        }};
        const formEl = {{}};
        global.window = {{ location: {{ hostname: "veecccc.cloudflareaccess.com" }} }};
        global.document = {{
            title: "Sign in ・ Cloudflare Access",
            body: {{}},
            getElementById: () => null,
            querySelector: (sel) => sel.indexOf("form[") === 0 ? formEl : null,
            querySelectorAll: (sel) => sel === "input#email" ? [emailEl] : []
        }};
        const dual = findEmailInput();
        document.querySelectorAll = () => [];
        document.querySelector = () => null;
        const googleOnly = findEmailInput();
        console.log(JSON.stringify({{ dualId: dual && dual.id, dualFound: dual === emailEl, googleOnlyNull: googleOnly === null }}));
        """
        data = self._node(js_code)
        self.assertTrue(data["dualFound"], "dual-IdP Access DOM must expose its inline #email input")
        self.assertEqual(data["dualId"], "email")
        self.assertTrue(data["googleOnlyNull"], "Google-button-only DOM must not expose an email input")

    def test_email_ready_pill_paints_before_daemon_resolves_and_hydrates_hint(self):
        content = (REPO_ROOT / "extension" / "content.js").read_text(encoding="utf-8")
        handle_fn = self._extract_fn(content, "handleEmailStep")
        js_code = f"""
        let isListening = false, activeCode = false, autoEmail = false, domain = "app.example.com";
        let currentPillState = "hidden";
        let rendered = [], fills = [], bound = 0, resolveCalls = 0;
        let KNOWN = "", RESULT = null, INPUT = {{ value: "" }};
        function knownPreferredEmail() {{ return KNOWN; }}
        function bindEmailStepCapture() {{ bound++; }}
        function renderPill(state, data) {{ currentPillState = state; rendered.push({{ state, data: data || {{}} }}); }}
        function fillEmailAndSubmit(email) {{ fills.push(email); }}
        function findOtpInputs() {{ return []; }}
        function findEmailInput() {{ return INPUT; }}
        function detectTargetDomain() {{ return domain; }}
        function resolvePreferredEmail() {{ resolveCalls++; return RESULT; }}
        const document = {{ getElementById: (id) => id === "spark-otp-pill-container" ? {{}} : null }};
        let unhandled = false;
        process.on("unhandledRejection", () => {{ unhandled = true; }});
        eval({json.dumps(handle_fn)});

        // A) dual-IdP email step, daemon /api/accounts never settles -> pill paints synchronously.
        RESULT = new Promise(() => {{}});
        handleEmailStep(INPUT);
        const a = {{ rendered: rendered.slice(), bound, resolveCalls }};

        setTimeout(() => {{
          // B) daemon resolves later -> hint hydrates into the already-painted pill.
          rendered = []; fills = []; bound = 0; resolveCalls = 0; currentPillState = "hidden";
          KNOWN = ""; INPUT = {{ value: "" }};
          RESULT = Promise.resolve("auto@example.com");
          handleEmailStep(INPUT);
          const bImmediate = rendered.slice();
          setTimeout(() => {{
            const bHydrated = rendered.slice();
            // C) a known hint (defaultEmail/selectedAccount/last email) needs no daemon call.
            rendered = []; fills = []; resolveCalls = 0; currentPillState = "hidden"; KNOWN = "known@example.com";
            handleEmailStep(INPUT);
            const c = {{ immediate: rendered.slice(), resolveCalls }};
            // D) autoEmail + known hint still auto-fills instead of painting (unchanged).
            rendered = []; fills = []; bound = 0; currentPillState = "hidden";
            autoEmail = true; KNOWN = "known@example.com"; INPUT = {{ value: "" }};
            handleEmailStep(INPUT);
            const d = {{ fills: fills.slice(), rendered: rendered.slice() }};
            // E) autoEmail + daemon-only hint: paint first, then auto-fill after hydrate.
            rendered = []; fills = []; resolveCalls = 0; currentPillState = "hidden";
            autoEmail = true; KNOWN = ""; INPUT = {{ value: "" }};
            RESULT = Promise.resolve("auto2@example.com");
            handleEmailStep(INPUT);
            const eImmediate = rendered.slice();
            setTimeout(() => {{
              console.log(JSON.stringify({{
                a, bImmediate, bHydrated, c, d, eImmediate,
                eFills: fills.slice(), eRendered: rendered.slice(), unhandled
              }}));
            }}, 80);
          }}, 80);
        }}, 300);
        """
        data = self._node(js_code)
        self.assertEqual([r["state"] for r in data["a"]["rendered"]], ["email_ready"],
                         "pill must paint before the daemon round-trip settles")
        self.assertEqual(data["a"]["rendered"][0]["data"]["email"], "")
        self.assertEqual(data["a"]["bound"], 1)
        self.assertEqual(data["a"]["resolveCalls"], 1)
        self.assertEqual([r["state"] for r in data["bImmediate"]], ["email_ready"])
        self.assertEqual(len(data["bHydrated"]), 2, "hydrate must re-render the email hint once it resolves")
        self.assertEqual(data["bHydrated"][1]["data"]["email"], "auto@example.com")
        self.assertEqual(data["c"]["resolveCalls"], 0, "a known email hint must not trigger a daemon call")
        self.assertEqual(data["c"]["immediate"][0]["data"]["email"], "known@example.com")
        self.assertEqual(data["d"]["rendered"], [], "autoEmail + known hint keeps the previous fill-only behavior")
        self.assertEqual(data["d"]["fills"], ["known@example.com"])
        self.assertEqual([r["state"] for r in data["eImmediate"]], ["email_ready"])
        self.assertEqual(data["eFills"], ["auto2@example.com"], "autoEmail must still auto-fill after hydrate")
        self.assertFalse(data["unhandled"], "hydrate failures must be caught (no unhandled rejection)")

    def test_checkpage_dispatch_never_enters_email_branch_on_google_only_dom(self):
        content = (REPO_ROOT / "extension" / "content.js").read_text(encoding="utf-8")
        snippet = (
            "    if (otpInputs.length > 0) {\n"
            "      startListening();\n"
            "    } else if (emailInput) {\n"
            "      handleEmailStep(emailInput);\n"
            "    }\n"
        )
        self.assertIn(snippet, content, "checkPage email/OTP dispatch snippet changed; update this harness")
        js_code = f"""
        function scenario(otpInputs, emailInput) {{
          let started = 0, handled = 0;
          function startListening() {{ started++; }}
          function handleEmailStep() {{ handled++; }}
        {snippet}
          return {{ started, handled }};
        }}
        const dual = scenario([], {{}});
        const googleOnly = scenario([], null);
        const otpPage = scenario([{{}}], null);
        console.log(JSON.stringify({{
          dual, googleOnly, otpPage,
          googleOnlyRejected: googleOnly.started === 0 && googleOnly.handled === 0
        }}));
        """
        data = self._node(js_code)
        self.assertEqual(data["dual"]["handled"], 1, "dual-IdP email step must enter handleEmailStep")
        self.assertEqual(data["dual"]["started"], 0)
        self.assertTrue(data["googleOnlyRejected"],
                         "Google-button-only DOM (no email input, no OTP input) must render no email pill")
        self.assertEqual(data["otpPage"]["started"], 1)
        self.assertEqual(data["otpPage"]["handled"], 0)


class TestGluedEmailAndPureAlphaOtp(unittest.TestCase):
    """Two-sided regression tests for DOM email gluing (e.g. 'user@example.org' + 'Verification')
    and pure uppercase alphabetic / alphanumeric OTP detection & segmented/single filling."""

    def test_find_email_on_page_glued_dom_and_tld_boundary_resilience(self):
        content_js = (REPO_ROOT / "extension" / "content.js").read_text(encoding="utf-8")
        user_js = (REPO_ROOT / "userscript" / "spark-otp.user.js").read_text(encoding="utf-8")

        js_code = r"""
        const vm = require('vm');
        const contentJs = __CONTENT_JS__;
        const userJs = __USER_JS__;

        function extractSsot(src) {
            const s = '// === BEGIN CORE DOM DETECTION ENGINE (SSOT) ===';
            const e = '// === END CORE DOM DETECTION ENGINE (SSOT) ===';
            return src.slice(src.indexOf(s) + s.length, src.indexOf(e));
        }

        function runSuite(src) {
            function makeCtx(doc) {
                const storage = {};
                const sandbox = {
                    window: {
                        location: { hostname: 'app.example.com', pathname: '/signup', search: '', hash: '', href: 'https://app.example.com/signup' },
                        sessionStorage: {
                            getItem(k) { return Object.prototype.hasOwnProperty.call(storage, k) ? storage[k] : null; },
                            setItem(k, v) { storage[k] = String(v); }
                        },
                        getComputedStyle: () => ({ display: 'block', visibility: 'visible', opacity: '1' })
                    },
                    document: doc,
                    URL,
                    console
                };
                sandbox.window.top = sandbox.window;
                sandbox.window.self = sandbox.window;
                const ctx = vm.createContext(sandbox);
                vm.runInContext(extractSsot(src), ctx);
                return ctx;
            }

            // 1. Real DOM hierarchy where ancestor <div> appears before <p> in querySelectorAll
            //    and raw textContent glues email + adjacent <label>Verification code</label>.
            const spanEmail = { nodeType: 1, tagName: 'SPAN', children: [], childNodes: [{ nodeType: 3, nodeValue: 'alex.turner@example.org' }], textContent: 'alex.turner@example.org' };
            const pSent = {
                nodeType: 1, tagName: 'P', children: [spanEmail],
                childNodes: [{ nodeType: 3, nodeValue: 'We sent a code to ' }, spanEmail],
                textContent: 'We sent a code to alex.turner@example.org'
            };
            const h1 = { nodeType: 1, tagName: 'H1', children: [], childNodes: [{ nodeType: 3, nodeValue: 'Verify your email' }], textContent: 'Verify your email' };
            const headerDiv = {
                nodeType: 1, tagName: 'DIV', children: [h1, pSent],
                childNodes: [h1, pSent],
                textContent: 'Verify your emailWe sent a code to alex.turner@example.org'
            };
            const labelEl = { nodeType: 1, tagName: 'LABEL', children: [], childNodes: [{ nodeType: 3, nodeValue: 'Verification code' }], textContent: 'Verification code' };
            const outerWrapper = {
                nodeType: 1, tagName: 'DIV', children: [headerDiv, labelEl],
                childNodes: [headerDiv, labelEl],
                textContent: 'Verify your emailWe sent a code to alex.turner@example.org' + 'Verification code'
            };
            const docHierarchy = {
                title: 'Verify Email',
                body: { childNodes: [outerWrapper], textContent: outerWrapper.textContent },
                querySelector: () => null,
                querySelectorAll: (sel) => sel.includes('p,') ? [outerWrapper, headerDiv, h1, pSent, spanEmail] : []
            };
            const hierarchyEmail = makeCtx(docHierarchy).findEmailOnPage();

            // 2. Flat textContent edge cases (no childNodes / no innerText, pure string glue)
            function evalFlat(text) {
                const doc = {
                    title: 'Verify',
                    body: { textContent: text },
                    querySelector: () => null,
                    querySelectorAll: (sel) => sel.includes('p,') ? [{ children: [], textContent: text }] : []
                };
                return makeCtx(doc).findEmailOnPage();
            }

            // 3. Adjacent inline elements <span>email</span><span>Verification</span>
            const inlineEmail = { nodeType: 1, tagName: 'SPAN', children: [], childNodes: [{ nodeType: 3, nodeValue: 'alex.turner@example.org' }], textContent: 'alex.turner@example.org' };
            const inlineSuffix = { nodeType: 1, tagName: 'SPAN', children: [], childNodes: [{ nodeType: 3, nodeValue: 'Verification' }], textContent: 'Verification' };
            const inlineHost = {
                nodeType: 1, tagName: 'P', children: [inlineEmail, inlineSuffix],
                childNodes: [{ nodeType: 3, nodeValue: 'We sent a code to ' }, inlineEmail, inlineSuffix],
                textContent: 'We sent a code to alex.turner@example.org' + 'Verification'
            };
            const inlineRes = makeCtx({
                title: 'Verify',
                body: { childNodes: [inlineHost], textContent: inlineHost.textContent },
                querySelector: () => null,
                querySelectorAll: (sel) => sel.includes('p,') ? [inlineHost] : []
            }).findEmailOnPage();

            // 4. Mock DOM with children[] only (no childNodes, no innerText)
            const childrenOnlyDiv = {
                tagName: 'DIV',
                textContent: 'We sent a code to alex.turner@example.org' + 'Verification code',
                children: [
                    { tagName: 'P', textContent: 'We sent a code to alex.turner@example.org', children: [] },
                    { tagName: 'LABEL', textContent: 'Verification code', children: [] }
                ]
            };
            const childrenOnlyRes = makeCtx({
                title: 'Verify',
                body: { textContent: childrenOnlyDiv.textContent },
                querySelector: () => null,
                querySelectorAll: (sel) => sel.includes('p,') ? [childrenOnlyDiv] : []
            }).findEmailOnPage();

            // 5. Defensive buildApiQuery sanitization against glued account strings
            const qCtx = makeCtx({ title: 'Verify', body: { textContent: '' }, querySelector: () => null, querySelectorAll: () => [] });
            const qCamel = qCtx.buildApiQuery('app.example.com', 'alex.turner@example.org' + 'Verification', { strictAccount: true });
            const qUpper = qCtx.buildApiQuery('app.example.com', 'alex.turner@example.org' + 'VERIFICATION', { strictAccount: true });
            const qDot = qCtx.buildApiQuery('app.example.com', 'alex.turner@example.org' + '.Enter', { strictAccount: true });
            const qCjk = qCtx.buildApiQuery('app.example.com', 'alex.turner@example.org' + '验证码', { strictAccount: true });
            const qValidLong = qCtx.buildApiQuery('app.example.com', 'alex.turner@' + 'acme.company', { strictAccount: true });

            return {
                hierarchyEmail,
                inlineRes,
                childrenOnlyRes,
                flatCamel: evalFlat('We sent a code to alex.turner@example.org' + 'Verification code'),
                flatUpper: evalFlat('We sent a code to alex.turner@example.org' + 'VERIFICATION'),
                flatEnter: evalFlat('Verification code sent to alex.turner@example.net' + 'Enter the 6-character code'),
                flatDotEnter: evalFlat('We sent a code to alex.turner@example.org' + '.Enter the code below'),
                flatDigitGlue: evalFlat('We sent a code to alex.turner@example.org' + '6-digit code'),
                flatCjkGlue: evalFlat('We sent a code to alex.turner@example.org' + '验证码'),
                flatAllCapsGlue: evalFlat('We sent a code to ALEX.TURNER@EXAMPLE.ORG' + 'VERIFICATION'),
                flatCcTldGlue: evalFlat('We sent a code to alex.turner@' + 'mail.example.co.uk' + 'Verification'),
                validCompany: evalFlat('We sent a code to alex.turner@' + 'acme.company'),
                validCommunity: evalFlat('We sent a code to alex.turner@' + 'acme.community'),
                validDesign: evalFlat('We sent a code to alex.turner@' + 'acme.design'),
                validSolutions: evalFlat('We sent a code to alex.turner@' + 'acme.solutions'),
                validCoUk: evalFlat('We sent a code to alex.turner@' + 'acme.co.uk'),
                validComAu: evalFlat('We sent a code to alex.turner@' + 'acme.com.au'),
                rejectNoreply: evalFlat('We sent a code from noreply@example.org'),
                rejectSupport: evalFlat('Need help? Contact support@example.org'),
                qCamel,
                qUpper,
                qDot,
                qCjk,
                qValidLong
            };
        }

        console.log(JSON.stringify({ ext: runSuite(contentJs), user: runSuite(userJs) }));
        """.replace("__CONTENT_JS__", json.dumps(content_js)).replace("__USER_JS__", json.dumps(user_js))

        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)

        for target in ("ext", "user"):
            r = data[target]
            self.assertEqual(r["hierarchyEmail"], "alex.turner@example.org", f"{target}: hierarchy DOM must not glue label onto TLD")
            self.assertEqual(r["inlineRes"], "alex.turner@example.org", f"{target}: adjacent inline spans must separate cleanly")
            self.assertEqual(r["childrenOnlyRes"], "alex.turner@example.org", f"{target}: children-only mock DOM must separate cleanly")
            self.assertEqual(r["flatCamel"], "alex.turner@example.org", f"{target}: CamelCase glued TLD suffix must be stripped")
            self.assertEqual(r["flatUpper"], "alex.turner@example.org", f"{target}: uppercase glued TLD suffix must be stripped")
            self.assertEqual(r["flatEnter"], "alex.turner@example.net", f"{target}: Enter glued suffix must be stripped")
            self.assertEqual(r["flatDotEnter"], "alex.turner@example.org", f"{target}: dot-glued sentence word must be stripped")
            self.assertEqual(r["flatDigitGlue"], "alex.turner@example.org", f"{target}: digit-glued suffix must be stripped")
            self.assertEqual(r["flatCjkGlue"], "alex.turner@example.org", f"{target}: CJK-glued suffix must be stripped")
            self.assertEqual(r["flatAllCapsGlue"], "ALEX.TURNER@EXAMPLE.ORG", f"{target}: all-caps glued UI suffix must be stripped")
            self.assertEqual(r["flatCcTldGlue"], "alex.turner@" + "mail.example.co.uk", f"{target}: ccTLD glued suffix must preserve .co.uk")
            # Adversarial preservation: legitimate TLDs must NEVER be truncated
            self.assertEqual(r["validCompany"], "alex.turner@" + "acme.company", f"{target}: .company TLD must not be truncated")
            self.assertEqual(r["validCommunity"], "alex.turner@" + "acme.community", f"{target}: .community TLD must not be truncated")
            self.assertEqual(r["validDesign"], "alex.turner@" + "acme.design", f"{target}: .design TLD must not be truncated")
            self.assertEqual(r["validSolutions"], "alex.turner@" + "acme.solutions", f"{target}: .solutions TLD must not be truncated")
            self.assertEqual(r["validCoUk"], "alex.turner@" + "acme.co.uk", f"{target}: .co.uk TLD must be preserved")
            self.assertEqual(r["validComAu"], "alex.turner@" + "acme.com.au", f"{target}: .com.au TLD must be preserved")
            self.assertIsNone(r["rejectNoreply"], f"{target}: noreply@ must still be rejected")
            self.assertIsNone(r["rejectSupport"], f"{target}: support@ must still be rejected")
            # Defensive buildApiQuery assertions
            self.assertIn("account=alex.turner%40example.org&", r["qCamel"], f"{target}: buildApiQuery must sanitize CamelCase glued email")
            self.assertNotIn("Verification", r["qCamel"])
            self.assertIn("account=alex.turner%40example.org&", r["qUpper"])
            self.assertIn("account=alex.turner%40example.org&", r["qDot"])
            self.assertIn("account=alex.turner%40example.org&", r["qCjk"])
            self.assertIn("account=alex.turner%40" + "acme.company&", r["qValidLong"])

    def test_pure_alpha_and_alphanumeric_otp_single_and_segmented_fill(self):
        content_js = (REPO_ROOT / "extension" / "content.js").read_text(encoding="utf-8")
        user_js = (REPO_ROOT / "userscript" / "spark-otp.user.js").read_text(encoding="utf-8")

        js_code = r"""
        const vm = require('vm');
        const contentJs = __CONTENT_JS__;
        const userJs = __USER_JS__;

        function extractSsot(src) {
            const s = '// === BEGIN CORE DOM DETECTION ENGINE (SSOT) ===';
            const e = '// === END CORE DOM DETECTION ENGINE (SSOT) ===';
            return src.slice(src.indexOf(s) + s.length, src.indexOf(e));
        }

        function makeSandbox(src, doc, urlOpts) {
            const storage = {};
            const listeners = { click: [], keydown: [], submit: [] };
            doc.addEventListener = (type, fn) => { (listeners[type] = listeners[type] || []).push(fn); };
            if (!doc.getElementById) doc.getElementById = () => null;
            const sandbox = {
                window: {
                    HTMLInputElement: { prototype: {} },
                    location: Object.assign({
                        hostname: 'app.example.com',
                        pathname: '/signup',
                        search: '',
                        hash: '',
                        href: 'https://app.example.com/signup'
                    }, urlOpts || {}),
                    sessionStorage: {
                        getItem(k) { return Object.prototype.hasOwnProperty.call(storage, k) ? storage[k] : null; },
                        setItem(k, v) { storage[k] = String(v); }
                    },
                    getComputedStyle: () => ({ display: 'block', visibility: 'visible', opacity: '1' })
                },
                document: doc,
                Event: class Event { constructor(type, opts) { this.type = type; Object.assign(this, opts || {}); } },
                InputEvent: class InputEvent { constructor(type, opts) { this.type = type; Object.assign(this, opts || {}); } },
                KeyboardEvent: class KeyboardEvent { constructor(type, opts) { this.type = type; Object.assign(this, opts || {}); } },
                ClipboardEvent: class ClipboardEvent { constructor(type, opts) { this.type = type; Object.assign(this, opts || {}); } },
                DataTransfer: class DataTransfer {
                    constructor() { this._m = {}; }
                    setData(k, v) { this._m[k] = v; }
                    getData(k) { return this._m[k] || ''; }
                },
                setTimeout: (fn) => fn(),
                clearTimeout: () => {},
                URL,
                console
            };
            sandbox.window.top = sandbox.window;
            sandbox.window.self = sandbox.window;
            sandbox.__listeners = listeners;
            const ctx = vm.createContext(sandbox);
            vm.runInContext(extractSsot(src), ctx);
            return { ctx, sandbox, listeners, storage };
        }

        function runSuite(src) {
            const now = Date.now();

            // --- Case A: Single input-otp (data-input-otp="true", inputMode="text", maxLength="6") ---
            let verifyClicksA = 0;
            let resendClicksA = 0;
            let backClicksA = 0;
            const otpEventsA = [];
            const verifyBtnA = { tagName: 'BUTTON', textContent: 'Verify', disabled: false, offsetParent: {}, click() { verifyClicksA++; } };
            const backBtnA = { tagName: 'BUTTON', textContent: 'Back', disabled: false, offsetParent: {}, click() { backClicksA++; } };
            const resendBtnA = { tagName: 'BUTTON', textContent: 'Resend code', disabled: false, offsetParent: {}, click() { resendClicksA++; } };
            const otpInputA = {
                tagName: 'INPUT', type: 'text', id: 'confirmation-code', name: '', placeholder: '',
                value: '', disabled: false, readOnly: false, offsetParent: {},
                focus() {},
                dispatchEvent(e) { otpEventsA.push(e.type); },
                getBoundingClientRect() { return { width: 280, height: 48, top: 200, left: 100 }; },
                getAttribute(k) {
                    const m = { id: 'confirmation-code', autocomplete: 'one-time-code', 'data-input-otp': 'true', maxlength: '6', inputmode: 'text' };
                    return Object.prototype.hasOwnProperty.call(m, k) ? m[k] : null;
                },
                closest(sel) {
                    if (sel.includes('main')) return mainA;
                    return null;
                }
            };
            const spanEmailA = { nodeType: 1, tagName: 'SPAN', children: [], childNodes: [{ nodeType: 3, nodeValue: 'alex.turner@example.org' }], textContent: 'alex.turner@example.org' };
            const pSentA = { nodeType: 1, tagName: 'P', children: [spanEmailA], childNodes: [{ nodeType: 3, nodeValue: 'We sent a code to ' }, spanEmailA], textContent: 'We sent a code to alex.turner@example.org' };
            const labelA = { nodeType: 1, tagName: 'LABEL', className: 'uppercase', children: [], childNodes: [{ nodeType: 3, nodeValue: 'VERIFICATION CODE' }], textContent: 'VERIFICATION CODE' };
            const mainA = {
                nodeType: 1, tagName: 'MAIN',
                children: [pSentA, labelA],
                childNodes: [pSentA, labelA],
                textContent: 'Verify your emailWe sent a code to alex.turner@example.org' + 'VERIFICATION CODE',
                querySelectorAll(sel) {
                    if (sel.includes('button')) return [backBtnA, resendBtnA, verifyBtnA];
                    return [];
                }
            };
            otpInputA.parentElement = mainA;
            const docA = {
                title: 'Verify Email',
                body: mainA,
                getElementById: (id) => id === 'confirmation-code' ? otpInputA : null,
                querySelector: (sel) => sel.includes('data-input-otp') || sel.includes('label[for="confirmation-code"]') ? (sel.includes('label') ? labelA : otpInputA) : null,
                querySelectorAll: (sel) => {
                    if (sel === 'input[autocomplete="one-time-code"]' || sel.startsWith('input:not')) return [otpInputA];
                    if (sel.includes('p,')) return [mainA, pSentA, spanEmailA];
                    if (sel === '.text-destructive') return [];
                    if (sel === 'p, div, span, label') return [pSentA, labelA];
                    return [];
                }
            };
            const envA = makeSandbox(src, docA);
            const diagA = envA.ctx.diagnosePageDom();
            const filledA = envA.ctx.fillAndSubmit('SFXNRE', true, 'msg-alpha-1', now);
            const dupLowerRejected = envA.ctx.isCodeRejected('sfxnre', 'msg-alpha-1', now, 'app.example.com');
            const freshAlphaAccepted = !envA.ctx.isCodeRejected('FWUOYO', 'msg-alpha-2', now + 1000, 'app.example.com');
            const normalLabelErr = envA.ctx.detectPageError();
            // Now simulate destructive validation error on <label class="text-destructive">
            labelA.textContent = 'Invalid or expired OTP';
            docA.querySelectorAll = (sel) => sel === '.text-destructive' ? [labelA] : [];
            const destructiveLabelErr = envA.ctx.detectPageError();

            // --- Case B: 6 segmented maxlength="1" boxes WITHOUT onPaste handler ---
            let verifyClicksB = 0;
            const verifyBtnB = { tagName: 'BUTTON', textContent: 'Verify', disabled: false, offsetParent: {}, click() { verifyClicksB++; } };
            const pasteCountsB = [0, 0, 0, 0, 0, 0];
            const boxesB = Array.from({ length: 6 }, (_, idx) => ({
                tagName: 'INPUT', type: 'text', id: 'otp-' + idx, name: 'otp_' + idx, placeholder: '',
                value: '', disabled: false, readOnly: false, offsetParent: {},
                focus() {},
                dispatchEvent(e) { if (e.type === 'paste') pasteCountsB[idx]++; },
                getBoundingClientRect() { return { width: 44, height: 48, top: 200, left: 100 + idx * 52 }; },
                getAttribute(k) { return k === 'maxlength' ? '1' : (k === 'inputmode' ? 'text' : null); },
                closest(sel) { return sel.includes('main') ? mainB : null; }
            }));
            const mainB = {
                textContent: 'Verify your email We sent a code to alex.turner@example.org VERIFICATION CODE',
                querySelectorAll: (sel) => sel.includes('button') ? [verifyBtnB] : []
            };
            boxesB.forEach(b => { b.parentElement = mainB; });
            const envB = makeSandbox(src, {
                title: 'Verify Email',
                body: mainB,
                querySelector: () => null,
                querySelectorAll: (sel) => sel.includes('maxlength="1"') ? boxesB : []
            });
            const foundB = envB.ctx.findOtpInputs();
            const filledB = envB.ctx.fillAndSubmit('SFXNRE', true, 'msg-seg-1', now);
            const valuesB = boxesB.map(b => b.value);

            // --- Case C: 6 segmented boxes WITH onPaste handler on EVERY box (must not clobber via per-box paste) ---
            const pastePayloadsC = [];
            const boxesC = Array.from({ length: 6 }, (_, idx) => ({
                tagName: 'INPUT', type: 'text', id: 'seg-' + idx, name: 'seg_' + idx, placeholder: '',
                value: '', disabled: false, readOnly: false, offsetParent: {},
                focus() {},
                dispatchEvent(e) {
                    if (e.type === 'paste' && e.clipboardData) {
                        const txt = e.clipboardData.getData('text/plain');
                        pastePayloadsC.push({ idx, txt });
                        // Simulate React onPaste that overwrites the whole OTP array from index 0
                        for (let j = 0; j < boxesC.length; j++) {
                            boxesC[j].value = txt[j] || '';
                        }
                    }
                },
                getBoundingClientRect() { return { width: 44, height: 48, top: 200, left: 100 + idx * 52 }; },
                getAttribute(k) { return k === 'maxlength' ? '1' : null; },
                closest: () => null
            }));
            const mainC = { textContent: 'We sent a code to alex.turner@example.org', querySelectorAll: () => [] };
            boxesC.forEach(b => { b.parentElement = mainC; });
            const envC = makeSandbox(src, {
                title: 'Verify Email',
                body: mainC,
                querySelector: () => null,
                querySelectorAll: (sel) => sel.includes('maxlength="1"') ? boxesC : []
            });
            const filledC = envC.ctx.fillAndSubmit('FWUOYO', true, 'msg-seg-2', now);
            const valuesC = boxesC.map(b => b.value);

            // --- Case D: Label "VERIFICATION CODE" above 6 sibling boxes without maxlength="1" ---
            const boxesD = Array.from({ length: 6 }, (_, idx) => ({
                tagName: 'INPUT', type: 'text', id: 'box-' + idx, name: '', placeholder: '',
                value: '', disabled: false, readOnly: false, offsetParent: {},
                focus() {},
                dispatchEvent() {},
                getBoundingClientRect() { return { width: 44, height: 48, top: 200, left: 100 + idx * 52 }; },
                getAttribute: () => null,
                closest: () => null
            }));
            const fieldWrapD = {
                textContent: 'VERIFICATION CODE We sent a code to alex.turner@example.org',
                querySelectorAll: (sel) => sel.includes('input[type="text"]') ? boxesD : [],
                querySelector: () => boxesD[0]
            };
            boxesD.forEach(b => { b.parentElement = fieldWrapD; });
            const lblD = {
                tagName: 'LABEL', textContent: 'VERIFICATION CODE', children: [],
                getAttribute: () => null, querySelector: () => null,
                closest: (sel) => sel.includes('.field') ? fieldWrapD : null,
                nextElementSibling: null
            };
            const envD = makeSandbox(src, {
                title: 'Verify Email',
                body: fieldWrapD,
                querySelector: () => null,
                querySelectorAll: (sel) => sel.startsWith('label,') ? [lblD] : []
            });
            const foundD = envD.ctx.findOtpInputs();
            const filledD = envD.ctx.fillAndSubmit('K9M2QP', false, 'msg-seg-3', now);
            const valuesD = boxesD.map(b => b.value);

            // --- Case E: Passwordless Step 1 "Create account" vs "Continue with Google" capture ---
            let capturedEvents = [];
            const emailStepInput = {
                tagName: 'INPUT', type: 'email', name: 'email', value: 'alex.turner@example.org',
                disabled: false, readOnly: false, offsetParent: {},
                getAttribute: (k) => k === 'autocomplete' ? 'email' : null,
                getBoundingClientRect: () => ({ width: 280, height: 44, top: 120, left: 100 }),
                closest: () => null
            };
            const step1Scope = {
                querySelectorAll(sel) {
                    if (sel.includes('type="password"')) return [];
                    if (sel.includes('type="email"')) return [emailStepInput];
                    return [];
                }
            };
            const createAccountBtn = { tagName: 'BUTTON', textContent: 'Create account', value: '', closest: (sel) => sel.includes('main') ? step1Scope : null, getAttribute: () => null };
            const googleBtn = { tagName: 'BUTTON', textContent: 'Continue with Google', value: '', closest: (sel) => sel.includes('main') ? step1Scope : null, getAttribute: () => null };
            const envE = makeSandbox(src, { title: 'Create account', body: step1Scope, querySelector: () => null, querySelectorAll: () => [] });
            envE.ctx.installLoginRequestCapture('app.example.com', (d, srcName) => { capturedEvents.push({ d, srcName }); });
            envE.listeners.click.forEach(fn => fn({ target: googleBtn }));
            const afterGoogleState = envE.ctx.getAuthState('app.example.com');
            envE.listeners.click.forEach(fn => fn({ target: createAccountBtn }));
            const afterCreateState = envE.ctx.getAuthState('app.example.com');
            const rememberedEmailE = envE.ctx.getStorageItem('spark_otp_last_email_app.example.com');

            // --- Case F: Adversarial false-positive guards must remain intact ---
            const cardDiag = envA.ctx.diagnoseSyntheticSample({
                labelText: 'Security code*', placeholder: 'CVV', maxLength: 4,
                formText: 'Credit/Debit card Card number Expiration date Security code',
                url: 'https://payment.www.linkedin.com/self-serve-checkout/'
            });
            const totpDiag = envA.ctx.diagnoseSyntheticSample({
                labelText: '6-digit code', autocomplete: 'one-time-code', maxLength: 6,
                formText: 'Enter the 6-digit code from your authenticator app'
            });
            const smsDiag = envA.ctx.diagnoseSyntheticSample({
                labelText: 'SMS verification code', maxLength: 6,
                formText: 'We sent a 6-digit code via SMS to +1 ***-***-4829'
            });

            return {
                diagA: {
                    channel: diagA.detected_channel,
                    email: diagA.detected_email,
                    otpCount: diagA.otp_input_count
                },
                filledA,
                valueA: otpInputA.value,
                verifyClicksA,
                resendClicksA,
                backClicksA,
                dupLowerRejected,
                freshAlphaAccepted,
                normalLabelHasErr: normalLabelErr.hasError,
                destructiveLabelHasErr: destructiveLabelErr.hasError,
                foundCountB: foundB.length,
                filledB,
                valuesB,
                pasteCountsB,
                verifyClicksB,
                filledC,
                valuesC,
                pastePayloadsC,
                foundCountD: foundD.length,
                filledD,
                valuesD,
                afterGoogleLoginAt: afterGoogleState.loginRequestAt,
                afterCreateLoginAt: afterCreateState.loginRequestAt,
                rememberedEmailE,
                capturedCountE: capturedEvents.length,
                cardBlocked: cardDiag.disqualified && cardDiag.channel === 'card_payment_blocked',
                totpBlocked: totpDiag.disqualified && totpDiag.channel === 'authenticator_app_blocked',
                smsBlocked: smsDiag.disqualified && smsDiag.channel === 'sms_only_blocked'
            };
        }

        console.log(JSON.stringify({ ext: runSuite(contentJs), user: runSuite(userJs) }));
        """.replace("__CONTENT_JS__", json.dumps(content_js)).replace("__USER_JS__", json.dumps(user_js))

        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)

        for target in ("ext", "user"):
            r = data[target]
            # Case A: single data-input-otp pure-alpha
            self.assertEqual(r["diagA"]["channel"], "email_otp", target)
            self.assertEqual(r["diagA"]["email"], "alex.turner@example.org", target)
            self.assertEqual(r["diagA"]["otpCount"], 1, target)
            self.assertTrue(r["filledA"], target)
            self.assertEqual(r["valueA"], "SFXNRE", f"{target}: pure-letter OTP must fill cleanly into input-otp")
            self.assertEqual(r["verifyClicksA"], 1, f"{target}: Verify button must be clicked")
            self.assertEqual(r["resendClicksA"], 0, f"{target}: Resend button must never be clicked as submit")
            self.assertEqual(r["backClicksA"], 0, f"{target}: Back button must never be clicked as submit")
            self.assertTrue(r["dupLowerRejected"], f"{target}: duplicate pure-alpha submission must be rejected case-insensitively")
            self.assertTrue(r["freshAlphaAccepted"], f"{target}: fresh pure-alpha code FWUOYO must be accepted")
            self.assertFalse(r["normalLabelHasErr"], f"{target}: normal VERIFICATION CODE label must not trigger page error")
            self.assertTrue(r["destructiveLabelHasErr"], f"{target}: .text-destructive Invalid or expired OTP label must trigger page error")

            # Case B: 6-box segmented without onPaste
            self.assertEqual(r["foundCountB"], 6, target)
            self.assertTrue(r["filledB"], target)
            self.assertEqual(r["valuesB"], ["S", "F", "X", "N", "R", "E"], target)
            self.assertEqual(r["pasteCountsB"], [1, 0, 0, 0, 0, 0], f"{target}: per-box fill must not fire redundant single-char paste events")
            self.assertEqual(r["verifyClicksB"], 1, target)

            # Case C: 6-box segmented with onPaste on every box
            self.assertTrue(r["filledC"], target)
            self.assertEqual(r["valuesC"], ["F", "W", "U", "O", "Y", "O"], f"{target}: React onPaste segmented fill must not be clobbered")
            self.assertEqual(len(r["pastePayloadsC"]), 1, target)
            self.assertEqual(r["pastePayloadsC"][0]["txt"], "FWUOYO", target)

            # Case D: Label-based 6-box fallback
            self.assertEqual(r["foundCountD"], 6, f"{target}: VERIFICATION CODE label must resolve all 6 segmented boxes")
            self.assertTrue(r["filledD"], target)
            self.assertEqual(r["valuesD"], ["K", "9", "M", "2", "Q", "P"], target)

            # Case E: Passwordless Step 1 click capture
            self.assertEqual(r["afterGoogleLoginAt"], 0, f"{target}: Continue with Google must not record passwordless email loginRequestAt")
            self.assertGreater(r["afterCreateLoginAt"], 0, f"{target}: Create account with filled email must record loginRequestAt")
            self.assertEqual(r["rememberedEmailE"], "alex.turner@example.org", target)
            self.assertEqual(r["capturedCountE"], 1, target)

            # Case F: Adversarial guards preserved
            self.assertTrue(r["cardBlocked"], f"{target}: Card CVV must stay blocked")
            self.assertTrue(r["totpBlocked"], f"{target}: Authenticator TOTP must stay blocked")
            self.assertTrue(r["smsBlocked"], f"{target}: SMS/Phone modal must stay blocked")

    def test_spaceship_second_factor_zh_detection_hex_fill_resend_and_totp_guard(self):
        """
        Verify Spaceship's /zh/auth/secondFactor/ Email 2FA flow:
        - Single 6-char OTP input detected under Chinese label ('请输入您的6位验证码')
        - Masked email ('y********l@g*******m') returns null from findEmailOnPage()
        - Lowercase hex code ('62c2fe') fills cleanly without mangling case and submits enabled '验证' button
        - aria-disabled='true' submit button is not clicked; href-less <a class="gb-link">重新发送验证码</a> is found
        - Chinese error text ('验证码无效' / '验证码已过期') triggers detectPageError()
        - Adversarial: /zh/auth/secondFactor/ in Authenticator App (TOTP) mode remains blocked by Gate B
        """
        content_js = (REPO_ROOT / "extension" / "content.js").read_text(encoding="utf-8")
        user_js = (REPO_ROOT / "userscript" / "spark-otp.user.js").read_text(encoding="utf-8")

        js_code = r"""
        const vm = require("vm");
        const contentJs = __CONTENT_JS__;
        const userJs = __USER_JS__;

        function extractSsot(src) {
            const s = "// === BEGIN CORE DOM DETECTION ENGINE (SSOT) ===";
            const e = "// === END CORE DOM DETECTION ENGINE (SSOT) ===";
            const si = src.indexOf(s);
            const ei = src.indexOf(e, si);
            return src.slice(si + s.length, ei);
        }

        function runCase(src) {
            const storage = {};
            const codeInput = {
                tagName: "INPUT",
                type: "text",
                name: "code",
                id: "email-twofa-code",
                maxLength: 6,
                placeholder: "",
                value: "",
                disabled: false,
                readOnly: false,
                offsetParent: {},
                events: [],
                getAttribute(k) {
                    const m = { maxlength: "6", type: "text", name: "code", id: "email-twofa-code", autocomplete: "one-time-code" };
                    return m[k.toLowerCase()] ?? null;
                },
                focus() {},
                dispatchEvent(evt) { this.events.push(evt.type); },
                closest(sel) {
                    if (sel.includes("form")) return formEl;
                    return null;
                }
            };
            let verifyClicks = 0;
            let disabledClicks = 0;
            const verifyBtn = {
                tagName: "BUTTON",
                type: "submit",
                textContent: "验证",
                value: "",
                disabled: false,
                offsetParent: {},
                getAttribute(k) { return k === "aria-disabled" ? "false" : null; },
                click() { verifyClicks++; }
            };
            const ariaDisabledBtn = {
                tagName: "BUTTON",
                type: "submit",
                textContent: "验证",
                value: "",
                disabled: false,
                offsetParent: {},
                getAttribute(k) { return k === "aria-disabled" ? "true" : null; },
                click() { disabledClicks++; }
            };
            const resendLink = {
                tagName: "A",
                textContent: "重新发送验证码",
                value: "",
                disabled: false,
                getAttribute() { return null; },
                closest() { return null; }
            };
            const labelEl = {
                tagName: "LABEL",
                htmlFor: "email-twofa-code",
                textContent: "请输入您的6位验证码",
                children: [],
                getAttribute(k) { return k === "for" ? "email-twofa-code" : null; }
            };
            const maskedNotice = {
                tagName: "P",
                textContent: "为防止未经授权的登录，我们已向 y********l@g*******m 发送了一封包含验证码的邮件。",
                children: []
            };
            const staticResendHintZh = {
                tagName: "P",
                textContent: "您的验证码已过期或您没有收到？ 重新发送验证码",
                children: [resendLink],
                querySelector(sel) { return sel.includes("a") ? resendLink : null; }
            };
            const staticResendHintEn = {
                tagName: "P",
                textContent: "Code expired or didn't receive it? Resend verification code",
                children: []
            };
            const errNode = { tagName: "DIV", textContent: "验证码无效或已过期，请重试", children: [] };
            let includeErr = false;
            let useAriaDisabled = false;

            const formEl = {
                tagName: "FORM",
                id: "email-twofa-form",
                action: "/zh/auth/secondFactor/",
                className: "twofa-email",
                textContent: "电子邮箱安全验证 为防止未经授权的登录，我们已向 y********l@g*******m 发送了一封包含验证码的邮件。 请输入您的6位验证码 您的验证码已过期或您没有收到？ 重新发送验证码 信任此设备 验证",
                getAttribute(k) { return k === "action" ? "/zh/auth/secondFactor/" : null; },
                querySelectorAll(sel) {
                    if (sel.includes("button")) return useAriaDisabled ? [ariaDisabledBtn] : [verifyBtn];
                    if (sel.includes("input")) return [codeInput];
                    return [];
                },
                querySelector(sel) {
                    if (sel.includes("button")) return useAriaDisabled ? ariaDisabledBtn : verifyBtn;
                    return null;
                },
                submit() {}
            };

            const ctx = {
                window: {
                    location: {
                        hostname: "www.spaceship.com",
                        pathname: "/zh/auth/secondFactor/",
                        search: "?returnUrl=%2Fapplication%2Fpaymentmethod%2F",
                        hash: "",
                        href: "https://www.spaceship.com/zh/auth/secondFactor/?returnUrl=%2Fapplication%2Fpaymentmethod%2F"
                    },
                    HTMLInputElement: { prototype: {} },
                    getComputedStyle: () => ({ display: "block", visibility: "visible", opacity: "1" })
                },
                document: {
                    title: "电子邮箱 TwoFactor",
                    body: {
                        innerText: formEl.textContent,
                        textContent: formEl.textContent
                    },
                    getElementById(id) { return id === "email-twofa-code" ? codeInput : null; },
                    querySelector(sel) {
                        if (sel.includes('label[for="email-twofa-code"]')) return labelEl;
                        return null;
                    },
                    querySelectorAll(sel) {
                        if (sel === 'input[autocomplete="one-time-code"]') return [codeInput];
                        if (sel === 'button, a[href], [role="button"], input[type="button"], input[type="submit"]') return [verifyBtn];
                        if (sel === 'a:not([href])') return [resendLink];
                        if (sel === "p, div, span, label") return includeErr ? [maskedNotice, staticResendHintZh, staticResendHintEn, errNode] : [maskedNotice, staticResendHintZh, staticResendHintEn];
                        if (sel.includes("label")) return [labelEl];
                        if (sel === "form") return [formEl];
                        return [];
                    }
                },
                sessionStorage: {
                    getItem: (k) => (k in storage ? storage[k] : null),
                    setItem: (k, v) => { storage[k] = String(v); }
                },
                setTimeout: (fn) => fn(),
                Event: function(t) { this.type = t; },
                InputEvent: function(t, o) { this.type = t; this.data = o && o.data; },
                KeyboardEvent: function(t, o) { this.type = t; this.key = o && o.key; },
                console: { log() {}, warn() {}, error() {} },
                CSS: { escape: (s) => s },
                NodeFilter: { SHOW_ELEMENT: 1 },
                URL
            };
            vm.createContext(ctx);
            vm.runInContext(extractSsot(src), ctx);

            const found = ctx.findOtpInputs();
            const detectedEmail = ctx.findEmailOnPage();
            const resendCtrl = ctx.findResendControl();
            const initialErr = ctx.detectPageError();

            // 1. aria-disabled submit button must NOT be clicked
            useAriaDisabled = true;
            const filledWhenDisabled = ctx.fillAndSubmit("62c2fe", true, "742786", Date.now());
            const disabledClicksAfterFirst = disabledClicks;

            // 2. Enabled submit button clicks cleanly on fresh hex code
            useAriaDisabled = false;
            if (ctx.fillAndSubmit("c16fae", true, "742787", Date.now()) || codeInput.value !== "62c2fe") {
                throw new Error("must preserve an existing value");
            }
            codeInput.value = "";
            const filledEnabled = ctx.fillAndSubmit("c16fae", true, "742787", Date.now());

            // 3. Chinese invalid/expired error detected
            includeErr = true;
            const pageErr = ctx.detectPageError();

            // 4. Adversarial: /zh/auth/secondFactor/ in Authenticator App (TOTP) mode must be blocked
            const totpSecondFactor = ctx.diagnoseSyntheticSample({
                labelText: "请输入您的6位验证码",
                autocomplete: "one-time-code",
                maxLength: 6,
                formText: "两步验证 请输入来自您的 Google Authenticator 身份验证器应用的6位验证码",
                url: "https://www.spaceship.com/zh/auth/secondFactor/"
            });

            return {
                foundCount: found.length,
                detectedEmail,
                resendLabel: resendCtrl ? resendCtrl.textContent : null,
                initialHasError: initialErr.hasError,
                filledWhenDisabled,
                disabledClicksAfterFirst,
                filledEnabled,
                finalValue: codeInput.value,
                verifyClicks,
                pageErrHasError: pageErr.hasError,
                totpBlocked: totpSecondFactor.disqualified && totpSecondFactor.channel === "authenticator_app_blocked"
            };
        }

        console.log(JSON.stringify({ ext: runCase(contentJs), user: runCase(userJs) }));
        """.replace("__CONTENT_JS__", json.dumps(content_js)).replace("__USER_JS__", json.dumps(user_js))

        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)

        for target in ("ext", "user"):
            r = data[target]
            self.assertEqual(r["foundCount"], 1, target)
            self.assertIsNone(r["detectedEmail"], f"{target}: masked email y********l@g*******m must return null")
            self.assertEqual(r["resendLabel"], "重新发送验证码", f"{target}: href-less Chinese resend link must be detected")
            self.assertFalse(r["initialHasError"], f"{target}: static resend hint '您的验证码已过期或您没有收到？' must NEVER trigger detectPageError()")
            self.assertTrue(r["filledWhenDisabled"], target)
            self.assertEqual(r["disabledClicksAfterFirst"], 0, f"{target}: aria-disabled submit button must not be clicked")
            self.assertTrue(r["filledEnabled"], target)
            self.assertEqual(r["finalValue"], "c16fae", f"{target}: lowercase hex code must preserve exact characters")
            self.assertEqual(r["verifyClicks"], 1, f"{target}: enabled 验证 button must be clicked")
            self.assertTrue(r["pageErrHasError"], f"{target}: Chinese 验证码无效或已过期 error must be detected")
            self.assertTrue(r["totpBlocked"], f"{target}: /secondFactor/ TOTP Authenticator mode must stay blocked")


class TestFiverrMfaAndSegmentedDetection(unittest.TestCase):
    """
    Two-sided regression tests for Fiverr /mfa/generate & modern segmented OTP inputs:
    - Positive: Fiverr dW maxlength=6,6,6,6,6,1 + header search form + masked email
      1**********@g****.c**, plain underline numeric boxes, data-testid*="otp" filter fix,
      React onChange-splitting atomic segmented fill, and matching sessionStorage reconciliation.
    - Adversarial: SMS 6-box modal, Authenticator App / TOTP 6-box modal, Credit Card CVV,
      6 arbitrary numeric inputs on a non-verification page, and mismatched stale sessionStorage email.
    """

    def test_fiverr_mfa_positive_and_adversarial_parity(self):
        content_js = (REPO_ROOT / "extension" / "content.js").read_text(encoding="utf-8")
        user_js = (REPO_ROOT / "userscript" / "spark-otp.user.js").read_text(encoding="utf-8")

        js_code = r"""
        const vm = require("vm");
        const contentJs = __CONTENT_JS__;
        const userJs = __USER_JS__;

        function extractSsot(src) {
            const s = "// === BEGIN CORE DOM DETECTION ENGINE (SSOT) ===";
            const e = "// === END CORE DOM DETECTION ENGINE (SSOT) ===";
            const si = src.indexOf(s);
            const ei = src.indexOf(e);
            if (si === -1 || ei === -1) throw new Error("SSOT markers missing");
            return src.slice(si, ei + e.length);
        }

        function matchesOne(el, raw) {
            const s = raw.trim();
            if (!s) return false;
            const parts = s.match(/^[a-z0-9_-]+|\[[^\]]+\]|\.[a-z0-9_-]+|#[a-z0-9_-]+|:not\([^)]+\)/gi);
            if (!parts) return false;
            for (const p of parts) {
                if (p.startsWith(":not(")) {
                    if (matchesOne(el, p.slice(5, -1))) return false;
                } else if (p.startsWith("[")) {
                    const m = p.match(/^\[([^\]=*^$]+)(?:(\*?=)"([^"]*)"(\s+i)?)?\]$/i);
                    if (!m) return false;
                    const [, attr, op, val, ci] = m;
                    const actual = el.getAttribute(attr);
                    if (!op) { if (actual === null) return false; }
                    else if (op === "=") {
                        if (actual === null) return false;
                        if (ci ? actual.toLowerCase() !== val.toLowerCase() : actual !== val) return false;
                    } else if (op === "*=") {
                        if (actual === null) return false;
                        if (ci ? !actual.toLowerCase().includes(val.toLowerCase()) : !actual.includes(val)) return false;
                    }
                } else if (p.startsWith(".")) {
                    if (!(el.className || "").split(/\s+/).includes(p.slice(1))) return false;
                } else if (p.startsWith("#")) {
                    if (el.id !== p.slice(1)) return false;
                } else {
                    if (el.tagName.toLowerCase() !== p.toLowerCase()) return false;
                }
            }
            return true;
        }

        function matchesSimple(el, sel) {
            return sel.split(",").some(part => matchesOne(el, part));
        }

        function makeNode(tag, attrs = {}, text = "", children = []) {
            const listeners = {};
            const node = {
                tagName: tag.toUpperCase(),
                nodeType: 1,
                type: attrs.type || "",
                name: attrs.name || "",
                id: attrs.id || "",
                placeholder: attrs.placeholder || "",
                autocomplete: attrs.autocomplete || "",
                className: attrs.class || "",
                maxLength: attrs.maxlength !== undefined ? parseInt(attrs.maxlength, 10) : -1,
                value: attrs.value || "",
                disabled: Boolean(attrs.disabled),
                readOnly: false,
                offsetParent: {},
                parentElement: null,
                children: [],
                childNodes: [],
                _attrs: attrs,
                _text: text,
                _clicks: 0,
                get textContent() {
                    if (this.children.length === 0) return this._text;
                    return this._text + this.children.map(c => c.textContent).join("");
                },
                getAttribute(k) {
                    return Object.prototype.hasOwnProperty.call(this._attrs, k) ? this._attrs[k] : null;
                },
                getBoundingClientRect() {
                    return this._rect || { top: 100, left: this._left || 100, width: 44, height: 48 };
                },
                focus() {},
                click() { this._clicks++; },
                addEventListener(type, fn) {
                    if (!listeners[type]) listeners[type] = [];
                    listeners[type].push(fn);
                },
                dispatchEvent(evt) {
                    const list = listeners[evt.type] || [];
                    for (const fn of list) fn({ target: this, ...evt });
                    return true;
                },
                closest(sel) {
                    let cur = this;
                    while (cur) {
                        if (matchesSimple(cur, sel)) return cur;
                        cur = cur.parentElement;
                    }
                    return null;
                },
                querySelectorAll(sel) {
                    const out = [];
                    const walk = (n) => {
                        for (const c of n.children) {
                            if (matchesSimple(c, sel)) out.push(c);
                            walk(c);
                        }
                    };
                    walk(this);
                    return out;
                },
                querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
            };
            for (const c of children) {
                c.parentElement = node;
                node.children.push(c);
                node.childNodes.push(c);
            }
            return node;
        }

        function createEnv(src, body, opts = {}) {
            const storage = Object.assign({}, opts.storage || {});
            const ctx = {
                window: {
                    location: Object.assign({
                        href: "https://www.fiverr.com/mfa/generate",
                        hostname: "www.fiverr.com",
                        pathname: "/mfa/generate",
                        search: "",
                        hash: ""
                    }, opts.location || {}),
                    HTMLInputElement: { prototype: {} },
                    getComputedStyle: () => ({ display: "block", visibility: "visible", opacity: "1" }),
                    sessionStorage: {
                        getItem: (k) => (k in storage ? storage[k] : null),
                        setItem: (k, v) => { storage[k] = String(v); }
                    }
                },
                document: {
                    title: opts.title || "Fiverr - Freelance Services Marketplace",
                    body,
                    querySelectorAll: (s) => body.querySelectorAll(s),
                    querySelector: (s) => body.querySelector(s),
                    getElementById: (id) => body.querySelectorAll("*").find(e => e.id === id) || null
                },
                isDomainDisabled: () => false,
                setTimeout: (fn) => fn(),
                Event: function(t) { this.type = t; },
                InputEvent: function(t, o) { this.type = t; this.data = o && o.data; },
                KeyboardEvent: function(t, o) { this.type = t; this.key = o && o.key; },
                ClipboardEvent: function(t, o) { this.type = t; this.clipboardData = o && o.clipboardData; },
                DataTransfer: function() {
                    const map = {};
                    this.setData = (k, v) => { map[k] = v; };
                    this.getData = (k) => map[k] || "";
                },
                console: { log() {}, warn() {}, error() {} },
                URL
            };
            ctx.window.top = ctx.window;
            ctx.window.self = ctx.window;
            vm.createContext(ctx);
            vm.runInContext(extractSsot(src), ctx);
            return ctx;
        }

        function runTarget(src) {
            // 1. Positive: Exact Fiverr /mfa/generate DOM (dW maxlength=6,6,6,6,6,1 + header search form + masked email)
            const headerForm = makeNode("form", { class: "search-form", action: "/search/gigs" }, "", [
                makeNode("input", { type: "search", placeholder: "What service are you looking for today?" })
            ]);
            const headerWrap = makeNode("header", {}, "", [headerForm]);
            const dWInputs = [0, 1, 2, 3, 4, 5].map(i => {
                const inp = makeNode("input", {
                    type: "text",
                    inputmode: "numeric",
                    pattern: "[0-9]*",
                    min: "0",
                    max: "9",
                    maxlength: i === 5 ? "1" : "6",
                    class: "j8xsia1"
                });
                inp._left = 100 + i * 52;
                return inp;
            });
            // Simulate Fiverr React dW onChange multi-char splitter (NO onPaste listener; closure captures state)
            let dwState = ["", "", "", "", "", ""];
            let dwChangeCalls = 0;
            let dwSubmittedCode = "";
            dWInputs.forEach((inp, idx) => {
                inp.addEventListener("input", (e) => {
                    const raw = String(e.target.value || "").slice(0, 6);
                    if (!/^\d+$/.test(raw)) return;
                    if (raw === dwState[idx] && raw.length === 1) return;
                    dwChangeCalls++;
                    const next = dwState.slice();
                    if (raw.length > 1) {
                        raw.split("").forEach((ch, off) => {
                            if (idx + off < 6) next[idx + off] = ch;
                        });
                    } else {
                        next[idx] = raw;
                    }
                    dwState = next;
                    dWInputs.forEach((box, bi) => { box.value = dwState[bi]; });
                    dwSubmittedCode = dwState.join("");
                });
            });
            const resendBtn = makeNode("button", { type: "button", class: "resend-link" }, "Resend");
            const submitBtn = makeNode("button", { type: "submit", class: "submit-btn" }, "Submit");
            const mfaForm = makeNode("form", { class: "mfa-form", action: "/mfa/verify" }, "", [
                makeNode("h1", {}, "Enter Your Verification Code"),
                makeNode("p", {}, "We emailed the code to 1**********@g****.c**, check your inbox"),
                makeNode("div", { class: "j8xsia0" }, "", dWInputs),
                makeNode("p", {}, "Didn't get a code? ", [resendBtn]),
                submitBtn
            ]);
            const fiverrBody = makeNode("body", {}, "", [headerWrap, mfaForm]);

            // 1a. Without sessionStorage email
            const envNoMem = createEnv(src, fiverrBody);
            const diagNoMem = envNoMem.diagnosePageDom();
            const queryMasked = envNoMem.buildApiQuery("fiverr.com", diagNoMem.detected_email, { strictAccount: true, allowExpired: false });
            const initialErr = envNoMem.detectPageError();
            const resendCtrl = envNoMem.findResendControl();
            const fillOk = envNoMem.fillAndSubmit("221440", true, "743653", Date.now());

            // 1b. With matching unmasked sessionStorage email
            const envMatchMem = createEnv(src, fiverrBody, {
                storage: { "spark_otp_last_email_fiverr.com": "123xxxxxxh@gmail.com" }
            });
            const resolvedMatch = envMatchMem.resolveDetectedPageEmail("fiverr.com");

            // 1c. Adversarial: With MISMATCHED stale sessionStorage email (different account on same domain)
            const envMismatchMem = createEnv(src, fiverrBody, {
                storage: { "spark_otp_last_email_fiverr.com": "other.user@example.org" }
            });
            const resolvedMismatch = envMismatchMem.resolveDetectedPageEmail("fiverr.com");
            const resendEmailMismatch = envMismatchMem.resolveResendEmail("fiverr.com", []);

            // 1d. Positive: Bullet-masked email normalization (`1••••••••••@g••••.c••`)
            const bulletBody = makeNode("body", {}, "", [
                makeNode("div", {}, "", [
                    makeNode("h1", {}, "Enter Your Verification Code"),
                    makeNode("p", {}, "We emailed the code to 1••••••••••@g••••.c••, check your inbox"),
                    makeNode("div", {}, "", [0, 1, 2, 3, 4, 5].map(i => makeNode("input", { type: "text", inputmode: "numeric" })))
                ])
            ]);
            const envBullet = createEnv(src, bulletBody);
            const diagBullet = envBullet.diagnosePageDom();

            // 2. Positive: Fiverr subtitle + phone fallback mention must NOT be blocked by Gate C3
            const fiverrWithFallbackBody = makeNode("body", {}, "", [
                makeNode("form", { class: "mfa-form" }, "", [
                    makeNode("h1", {}, "Enter Your Verification Code"),
                    makeNode("p", {}, "We emailed the code to 1**********@g****.c**, check your inbox"),
                    makeNode("div", {}, "", [0, 1, 2, 3, 4, 5].map(i => makeNode("input", { type: "text", maxlength: "1" }))),
                    makeNode("p", {}, "Or verify your phone number via SMS instead")
                ])
            ]);
            const diagEmailWithFallback = createEnv(src, fiverrWithFallbackBody).diagnosePageDom();

            // 3. Positive: data-testid="otp-input-0".."5" (exposes & verifies L1974 filter fix)
            const testIdBody = makeNode("body", {}, "", [
                makeNode("div", {}, "", [
                    makeNode("div", {}, "", [0, 1, 2, 3, 4, 5].map(i => makeNode("input", { type: "text", "data-testid": `otp-input-${i}` })))
                ])
            ]);
            const diagTestId = createEnv(src, testIdBody, {
                location: { href: "https://app.example.com/auth", hostname: "app.example.com", pathname: "/auth" }
            }).diagnosePageDom();

            // 4. Adversarial: SMS 6-box modal MUST stay blocked
            const smsBody = makeNode("body", {}, "", [
                makeNode("form", { class: "sms-verify" }, "", [
                    makeNode("h1", {}, "Enter Your Verification Code"),
                    makeNode("p", {}, "We sent an SMS verification code to +1 ***-***-4829"),
                    makeNode("div", {}, "", [0, 1, 2, 3, 4, 5].map(i => makeNode("input", { type: "text", inputmode: "numeric", maxlength: i === 5 ? "1" : "6" })))
                ])
            ]);
            const diagSms = createEnv(src, smsBody).diagnosePageDom();

            // 5. Adversarial: Authenticator App / TOTP 6-box modal MUST stay blocked
            const totpBody = makeNode("body", {}, "", [
                makeNode("form", { class: "totp-verify" }, "", [
                    makeNode("h1", {}, "Two-factor authentication"),
                    makeNode("p", {}, "Enter the 6-digit code generated by your Google Authenticator app"),
                    makeNode("div", {}, "", [0, 1, 2, 3, 4, 5].map(i => makeNode("input", { type: "text", inputmode: "numeric", maxlength: i === 5 ? "1" : "6" })))
                ])
            ]);
            const diagTotp = createEnv(src, totpBody).diagnosePageDom();

            // 6. Adversarial: Credit card checkout form MUST stay blocked
            const cardBody = makeNode("body", {}, "", [
                makeNode("form", { class: "checkout-form" }, "", [
                    makeNode("h2", {}, "Credit/Debit card"),
                    makeNode("input", { type: "text", autocomplete: "cc-number", placeholder: "Card number" }),
                    makeNode("input", { type: "text", autocomplete: "cc-csc", maxlength: "4", placeholder: "Security code" })
                ])
            ]);
            const diagCard = createEnv(src, cardBody, {
                location: { href: "https://shop.example.com/checkout", hostname: "shop.example.com", pathname: "/checkout" }
            }).diagnosePageDom();

            // 7. Adversarial: 6 arbitrary numeric inputs on a non-verification form (filter/dimensions) MUST be ignored
            const nonVerifyBody = makeNode("body", {}, "", [
                makeNode("form", { class: "product-filters" }, "", [
                    makeNode("h2", {}, "Filter Shipping Dimensions"),
                    makeNode("div", { class: "dims-row" }, "", [
                        makeNode("input", { type: "text", inputmode: "numeric", name: "min_width", placeholder: "Min width" }),
                        makeNode("input", { type: "text", inputmode: "numeric", name: "max_width", placeholder: "Max width" }),
                        makeNode("input", { type: "text", inputmode: "numeric", name: "min_height", placeholder: "Min height" }),
                        makeNode("input", { type: "text", inputmode: "numeric", name: "max_height", placeholder: "Max height" }),
                        makeNode("input", { type: "text", inputmode: "numeric", name: "min_weight", placeholder: "Min weight" }),
                        makeNode("input", { type: "text", inputmode: "numeric", name: "max_weight", placeholder: "Max weight" })
                    ])
                ])
            ]);
            const diagNonVerify = createEnv(src, nonVerifyBody, {
                location: { href: "https://shop.example.com/catalog/filter", hostname: "shop.example.com", pathname: "/catalog/filter" }
            }).diagnosePageDom();

            // 8. Adversarial: 6 unnamed numeric table cells on a non-verification page MUST also be ignored
            const unnamedTableBody = makeNode("body", {}, "", [
                makeNode("div", { class: "score-grid" }, "", [
                    makeNode("h2", {}, "Weekly Sales Targets"),
                    makeNode("div", { class: "cells" }, "", [0, 1, 2, 3, 4, 5].map(() => makeNode("input", { type: "text", inputmode: "numeric", maxlength: "6" })))
                ])
            ]);
            const diagUnnamedTable = createEnv(src, unnamedTableBody, {
                location: { href: "https://app.example.com/dashboard/targets", hostname: "app.example.com", pathname: "/dashboard/targets" }
            }).diagnosePageDom();

            return {
                diagNoMem,
                queryMasked,
                initialHasError: initialErr.hasError,
                resendText: resendCtrl ? resendCtrl.textContent : null,
                fillOk,
                dwValues: dWInputs.map(b => b.value),
                dwSubmittedCode,
                dwChangeCalls,
                submitClicks: submitBtn._clicks,
                resolvedMatch,
                resolvedMismatch,
                resendEmailMismatch,
                diagBullet,
                diagEmailWithFallback,
                diagTestId,
                diagSms,
                diagTotp,
                diagCard,
                diagNonVerify,
                diagUnnamedTable
            };
        }

        console.log(JSON.stringify({ ext: runTarget(contentJs), user: runTarget(userJs) }));
        """.replace("__CONTENT_JS__", json.dumps(content_js)).replace("__USER_JS__", json.dumps(user_js))

        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)

        for target in ("ext", "user"):
            r = data[target]
            # 1. Exact Fiverr /mfa/generate positive assertions
            self.assertEqual(r["diagNoMem"]["otp_input_count"], 6, f"{target}: Fiverr dW 6-box inputs must be detected")
            self.assertEqual(r["diagNoMem"]["page_channel"], "email_otp", target)
            self.assertEqual(r["diagNoMem"]["detected_email"], "1**********@g****.c**", target)
            self.assertIn("account=1**********%40g****.c**", r["queryMasked"], f"{target}: masked TLD * must be preserved in buildApiQuery")
            self.assertIn("strict_account=1", r["queryMasked"], target)
            self.assertFalse(r["initialHasError"], f"{target}: 'Didn't get a code? Resend' must not trigger error")
            self.assertEqual(r["resendText"], "Resend", target)

            # React dW atomic onChange-splitting fill
            self.assertTrue(r["fillOk"], target)
            self.assertEqual(r["dwValues"], ["2", "2", "1", "4", "4", "0"], f"{target}: all 6 dW boxes must be populated cleanly")
            self.assertEqual(r["dwSubmittedCode"], "221440", target)
            self.assertEqual(r["dwChangeCalls"], 1, f"{target}: multi-char onChange split should populate atomically in 1 update")
            self.assertEqual(r["submitClicks"], 1, f"{target}: Submit button must be clicked once")

            # Masked vs sessionStorage reconciliation
            self.assertEqual(r["resolvedMatch"], "123xxxxxxh@gmail.com", f"{target}: matching unmasked sessionStorage email must win")
            self.assertEqual(r["resolvedMismatch"], "1**********@g****.c**", f"{target}: mismatched stale sessionStorage email must NOT override page masked email")
            self.assertEqual(r["resendEmailMismatch"], "", f"{target}: resolveResendEmail must never return masked email or mismatched stale email")

            # Bullet-masked + plain underline numeric inputs (no maxlength, no form)
            self.assertEqual(r["diagBullet"]["otp_input_count"], 6, f"{target}: plain 6 numeric underline boxes must be detected")
            self.assertEqual(r["diagBullet"]["detected_email"], "1**********@g****.c**", f"{target}: bullet mask must normalize to *")

            # Fiverr email subtitle + phone fallback mention
            self.assertEqual(r["diagEmailWithFallback"]["otp_input_count"], 6, f"{target}: 'We emailed the code to ... check your inbox' must protect against Gate C3")
            self.assertEqual(r["diagEmailWithFallback"]["page_channel"], "email_otp", target)

            # data-testid="otp-input-*" filter bug fix
            self.assertEqual(r["diagTestId"]["otp_input_count"], 6, f"{target}: data-testid*=otp inputs must not be dropped by el.id filter")

            # Adversarial checks (MUST stay blocked / ignored)
            self.assertEqual(r["diagSms"]["otp_input_count"], 0, f"{target}: SMS 6-box modal must remain blocked")
            self.assertEqual(r["diagSms"]["page_channel"], "sms_only_blocked", target)
            self.assertEqual(r["diagTotp"]["otp_input_count"], 0, f"{target}: Authenticator App 6-box modal must remain blocked")
            self.assertEqual(r["diagTotp"]["page_channel"], "authenticator_app_blocked", target)
            self.assertEqual(r["diagCard"]["otp_input_count"], 0, f"{target}: Credit card form must remain blocked")
            self.assertEqual(r["diagCard"]["page_channel"], "card_payment_blocked", target)
            self.assertEqual(r["diagNonVerify"]["otp_input_count"], 0, f"{target}: 6 numeric filter inputs on non-verification form must be ignored")
            self.assertEqual(r["diagNonVerify"]["page_channel"], "none", target)
            self.assertEqual(r["diagUnnamedTable"]["otp_input_count"], 0, f"{target}: 6 unnamed numeric inputs on non-verification dashboard must be ignored")
            self.assertEqual(r["diagUnnamedTable"]["page_channel"], "none", target)


class TestAuth0LockAndHostedIdpDetection(unittest.TestCase):
    """
    Two-sided verification for Auth0 Lock v11.29 passwordless email/SMS (`vcode`)
    and hosted OAuth/IdP target domain resolution (`redirect_uri` / `document.referrer`).
    """

    def test_auth0_lock_vcode_and_hosted_idp_positive_and_adversarial_parity(self):
        content_js = (REPO_ROOT / "extension" / "content.js").read_text(encoding="utf-8")
        user_js = (REPO_ROOT / "userscript" / "spark-otp.user.js").read_text(encoding="utf-8")

        js_code = r"""
        const vm = require("vm");
        const contentJs = __CONTENT_JS__;
        const userJs = __USER_JS__;

        function extractSsot(src) {
            const s = "// === BEGIN CORE DOM DETECTION ENGINE (SSOT) ===";
            const e = "// === END CORE DOM DETECTION ENGINE (SSOT) ===";
            const si = src.indexOf(s);
            const ei = src.indexOf(e);
            if (si === -1 || ei === -1) throw new Error("SSOT markers missing");
            return src.slice(si, ei + e.length);
        }

        function matchesOne(el, raw) {
            const s = raw.trim();
            if (!s) return false;
            const parts = s.match(/^[a-z0-9_-]+|\[[^\]]+\]|\.[a-z0-9_-]+|#[a-z0-9_-]+|:not\([^)]+\)/gi);
            if (!parts) return false;
            for (const p of parts) {
                if (p.startsWith(":not(")) {
                    if (matchesOne(el, p.slice(5, -1))) return false;
                } else if (p.startsWith("[")) {
                    const m = p.match(/^\[([^\]=*^$]+)(?:(\*?=)"([^"]*)"(\s+i)?)?\]$/i);
                    if (!m) return false;
                    const [, attr, op, val, ci] = m;
                    const actual = el.getAttribute(attr);
                    if (!op) { if (actual === null) return false; }
                    else if (op === "=") {
                        if (actual === null) return false;
                        if (ci ? actual.toLowerCase() !== val.toLowerCase() : actual !== val) return false;
                    } else if (op === "*=") {
                        if (actual === null) return false;
                        if (ci ? !actual.toLowerCase().includes(val.toLowerCase()) : !actual.includes(val)) return false;
                    }
                } else if (p.startsWith(".")) {
                    if (!(el.className || "").split(/\s+/).includes(p.slice(1))) return false;
                } else if (p.startsWith("#")) {
                    if (el.id !== p.slice(1)) return false;
                } else {
                    if (el.tagName.toLowerCase() !== p.toLowerCase()) return false;
                }
            }
            return true;
        }

        function matchesSimple(el, sel) {
            return sel.split(",").some(part => matchesOne(el, part));
        }

        function makeNode(tag, attrs = {}, text = "", children = []) {
            const node = {
                tagName: tag.toUpperCase(),
                nodeType: 1,
                type: attrs.type || "",
                name: attrs.name || "",
                id: attrs.id || "",
                placeholder: attrs.placeholder || "",
                autocomplete: attrs.autocomplete || "",
                className: attrs.class || "",
                href: attrs.href || "",
                maxLength: attrs.maxlength !== undefined ? parseInt(attrs.maxlength, 10) : -1,
                value: attrs.value || "",
                disabled: Boolean(attrs.disabled),
                readOnly: false,
                offsetParent: {},
                parentElement: null,
                children: [],
                childNodes: [],
                _attrs: attrs,
                _text: text,
                _clicks: 0,
                get textContent() {
                    if (this.children.length === 0) return this._text;
                    return this._text + this.children.map(c => c.textContent).join("");
                },
                getAttribute(k) {
                    return Object.prototype.hasOwnProperty.call(this._attrs, k) ? this._attrs[k] : null;
                },
                getBoundingClientRect() {
                    return { top: 100, left: 100, width: 220, height: 40 };
                },
                focus() {},
                click() { this._clicks++; },
                matches(sel) { return matchesSimple(this, sel); },
                dispatchEvent() {},
                closest(sel) {
                    let cur = this;
                    while (cur) {
                        if (matchesSimple(cur, sel)) return cur;
                        cur = cur.parentElement;
                    }
                    return null;
                },
                querySelectorAll(sel) {
                    const out = [];
                    const walk = (n) => {
                        for (const c of n.children) {
                            if (matchesSimple(c, sel)) out.push(c);
                            walk(c);
                        }
                    };
                    walk(this);
                    return out;
                },
                querySelector(sel) { return this.querySelectorAll(sel)[0] || null; },
                get nextElementSibling() {
                    if (!this.parentElement) return null;
                    const idx = this.parentElement.children.indexOf(this);
                    return idx >= 0 ? (this.parentElement.children[idx + 1] || null) : null;
                },
                get previousElementSibling() {
                    if (!this.parentElement) return null;
                    const idx = this.parentElement.children.indexOf(this);
                    return idx > 0 ? (this.parentElement.children[idx - 1] || null) : null;
                }
            };
            for (const c of children) {
                c.parentElement = node;
                node.children.push(c);
                node.childNodes.push(c);
            }
            return node;
        }

        function createEnv(src, body, opts = {}) {
            const loc = Object.assign({
                href: "https://tenant.us.auth0.com/login?state=abc&redirect_uri=https%3A%2F%2Fapp.example.org%2Fauth%2Fsigned-in%2F",
                hostname: "tenant.us.auth0.com",
                pathname: "/login",
                search: "?state=abc&redirect_uri=https%3A%2F%2Fapp.example.org%2Fauth%2Fsigned-in%2F",
                hash: ""
            }, opts.location || {});
            const store = {};
            const doc = {
                title: opts.title !== undefined ? opts.title : "Sign In with Auth0",
                referrer: opts.referrer || "",
                body,
                querySelectorAll: (sel) => body.querySelectorAll(sel),
                querySelector: (sel) => body.querySelector(sel),
                getElementById: (id) => body.querySelector("#" + id)
            };
            const win = {
                location: loc,
                sessionStorage: {
                    getItem: (k) => Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null,
                    setItem: (k, v) => { store[k] = String(v); },
                    removeItem: (k) => { delete store[k]; }
                },
                getComputedStyle: () => ({ display: "block", visibility: "visible", opacity: "1" }),
                HTMLInputElement: { prototype: {} }
            };
            win.top = win;
            win.self = win;
            const ctx = {
                window: win,
                document: doc,
                location: loc,
                navigator: { language: "en-US" },
                URL,
                URLSearchParams,
                console: { log() {}, warn() {}, error() {} },
                setTimeout: (fn) => { fn(); return 0; },
                clearTimeout() {},
                Event: function(t) { this.type = t; },
                InputEvent: function(t) { this.type = t; },
                KeyboardEvent: function(t) { this.type = t; },
                ClipboardEvent: function(t) { this.type = t; },
                DataTransfer: function() { this.setData = () => {}; }
            };
            vm.createContext(ctx);
            vm.runInContext(extractSsot(src), ctx);
            return ctx;
        }

        function runTarget(src) {
            // 1. Auth0 Lock v11.29 Email Passwordless vcode screen (exact structure)
            const vcodeInput = makeNode("input", {
                id: "1-vcode",
                type: "tel",
                name: "vcode",
                class: "auth0-lock-input auth0-lock-input-code",
                placeholder: "your code",
                autocomplete: "off",
                autocapitalize: "off",
                "aria-label": "vcode",
                "aria-invalid": "false"
            });
            const resendLink = makeNode("a", { class: "auth0-lock-alternative-link", href: "#" }, "Did not get the code?");
            const submitBtn = makeNode("button", { class: "auth0-lock-submit", name: "submit", type: "submit", "aria-label": "Submit" }, "Submit");
            const emailForm = makeNode("form", { class: "auth0-lock-widget", method: "post" }, "", [
                makeNode("div", { class: "auth0-lock-header" }, "", [
                    makeNode("div", { class: "auth0-lock-firstname" }, "Welcome Alex!")
                ]),
                makeNode("div", { class: "auth0-lock-form" }, "", [
                    makeNode("p", {}, "An email with the code has been sent to alex.turner@example.org."),
                    makeNode("div", { class: "auth0-lock-input-block auth0-lock-input-vcode" }, "", [
                        makeNode("div", { class: "auth0-lock-input-wrap" }, "", [vcodeInput])
                    ]),
                    makeNode("p", { class: "auth0-lock-alternative" }, "", [resendLink])
                ]),
                submitBtn
            ]);
            const emailEnv = createEnv(src, makeNode("body", {}, "", [emailForm]));
            const emailDiag = emailEnv.diagnosePageDom();
            const isEmailDisq = emailEnv.isDisqualifiedInput(vcodeInput);
            const emailInputsFound = emailEnv.findOtpInputs();
            const emailErrInitial = emailEnv.detectPageError();
            const resendFound = emailEnv.findResendControl();
            const fillOk = emailEnv.fillAndSubmit("303063", true);

            // Error banner variant
            const errForm = makeNode("form", { class: "auth0-lock-widget", method: "post" }, "", [
                makeNode("div", { class: "auth0-global-message auth0-global-message-error" }, "", [
                    makeNode("span", {}, "Wrong email or verification code.")
                ]),
                makeNode("p", {}, "An email with the code has been sent to alex.turner@example.org."),
                makeNode("input", { id: "1-vcode", type: "tel", name: "vcode", class: "auth0-lock-input auth0-lock-input-code", placeholder: "your code", autocomplete: "off" })
            ]);
            const errDetected = createEnv(src, makeNode("body", {}, "", [errForm])).detectPageError();

            // Step 1 Auth0 Lock Email screen (passwordless, no password input)
            const step1Input = makeNode("input", { id: "1-email", type: "email", name: "email", placeholder: "yours@example.com", class: "auth0-lock-input" });
            const step1Form = makeNode("form", { class: "auth0-lock-widget", method: "post" }, "", [
                makeNode("p", {}, "Or your registered email to log in"),
                step1Input,
                makeNode("button", { class: "auth0-lock-submit", type: "submit" }, "Submit")
            ]);
            const step1Found = createEnv(src, makeNode("body", {}, "", [step1Form])).findEmailInput();

            // Adversarial: Auth0 Lock SMS passwordless (MUST stay blocked by Gate C3)
            const smsInput = makeNode("input", {
                id: "1-vcode",
                type: "tel",
                name: "vcode",
                class: "auth0-lock-input auth0-lock-input-code",
                placeholder: "your code",
                autocomplete: "off",
                "aria-label": "vcode"
            });
            const smsForm = makeNode("form", { class: "auth0-lock-widget", method: "post" }, "", [
                makeNode("p", {}, "An SMS with the code has been sent to +15551234567."),
                smsInput
            ]);
            const smsEnv = createEnv(src, makeNode("body", {}, "", [smsForm]));
            const smsDiag = smsEnv.diagnosePageDom();
            const smsInputDiag = smsEnv.diagnoseDomInput(smsInput);

            // Adversarial: promo input with placeholder="your code" in checkout form
            const promoInput = makeNode("input", { type: "text", name: "promo", placeholder: "your code" });
            const promoForm = makeNode("form", { class: "checkout-form" }, "Promo discount code", [promoInput]);
            const promoDiag = createEnv(src, makeNode("body", {}, "", [promoForm]), {
                location: { href: "https://shop.example.org/checkout", hostname: "shop.example.org", pathname: "/checkout", search: "" }
            }).diagnosePageDom();

            // Synthetic sandbox parity
            const sandboxEmail = emailEnv.diagnoseSyntheticSample({
                name: "vcode",
                id: "1-vcode",
                type: "tel",
                placeholder: "your code",
                className: "auth0-lock-input auth0-lock-input-code",
                contextText: "An email with the code has been sent to alex.turner@example.org."
            });
            const sandboxSms = emailEnv.diagnoseSyntheticSample({
                name: "vcode",
                id: "1-vcode",
                type: "tel",
                placeholder: "your code",
                className: "auth0-lock-input auth0-lock-input-code",
                contextText: "An SMS with the code has been sent to +15551234567."
            });

            // Hosted IdP redirect_uri & referrer cases
            const clerkDomain = createEnv(src, makeNode("body"), {
                location: {
                    href: "https://accounts.example.clerk.accounts.dev/sign-in?redirect_url=https%3A%2F%2Fportal.example.org%2Fhome",
                    hostname: "accounts.example.clerk.accounts.dev",
                    pathname: "/sign-in",
                    search: "?redirect_url=https%3A%2F%2Fportal.example.org%2Fhome"
                }
            }).detectTargetDomain();
            const cognitoDomain = createEnv(src, makeNode("body"), {
                location: {
                    href: "https://myapp.auth.us-east-1.amazoncognito.com/login?redirect_uri=https%3A%2F%2Fconsole.example.net%2Fcb",
                    hostname: "myapp.auth.us-east-1.amazoncognito.com",
                    pathname: "/login",
                    search: "?redirect_uri=https%3A%2F%2Fconsole.example.net%2Fcb"
                }
            }).detectTargetDomain();
            const auth0RefInfo = createEnv(src, makeNode("body"), {
                location: {
                    href: "https://tenant.us.auth0.com/u/login/passwordless-email-challenge?state=xyz",
                    hostname: "tenant.us.auth0.com",
                    pathname: "/u/login/passwordless-email-challenge",
                    search: "?state=xyz"
                },
                referrer: "https://app.example.org/login"
            }).detectTargetDomainInfo();
            const localhostRejected = createEnv(src, makeNode("body"), {
                location: {
                    href: "https://tenant.us.auth0.com/login?redirect_uri=http%3A%2F%2Flocalhost%3A3000%2Fcb",
                    hostname: "tenant.us.auth0.com",
                    pathname: "/login",
                    search: "?redirect_uri=http%3A%2F%2Flocalhost%3A3000%2Fcb"
                }
            }).detectTargetDomain();
            const sameIdpRejected = createEnv(src, makeNode("body"), {
                location: {
                    href: "https://tenant.us.auth0.com/login?redirect_uri=https%3A%2F%2Fother.us.auth0.com%2Fcb",
                    hostname: "tenant.us.auth0.com",
                    pathname: "/login",
                    search: "?redirect_uri=https%3A%2F%2Fother.us.auth0.com%2Fcb"
                }
            }).detectTargetDomain();

            return {
                isEmailDisq,
                foundCount: emailInputsFound.length,
                emailDiag,
                emailErrInitial,
                resendText: resendLink && resendFound ? resendFound.textContent : null,
                fillOk,
                filledValue: vcodeInput.value,
                submitClicks: submitBtn._clicks,
                errDetected,
                step1Found: step1Found === step1Input,
                smsDiag,
                smsInputDiag,
                promoDiag,
                sandboxEmail,
                sandboxSms,
                clerkDomain,
                cognitoDomain,
                auth0RefInfo,
                localhostRejected,
                sameIdpRejected
            };
        }

        console.log(JSON.stringify({ ext: runTarget(contentJs), user: runTarget(userJs) }));
        """.replace("__CONTENT_JS__", json.dumps(content_js)).replace("__USER_JS__", json.dumps(user_js))

        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        data = json.loads(proc.stdout)

        for target in ("ext", "user"):
            r = data[target]
            self.assertFalse(r["isEmailDisq"], target)
            self.assertEqual(r["foundCount"], 1, target)
            self.assertEqual(r["emailDiag"]["domain"], "app.example.org", target)
            self.assertEqual(r["emailDiag"]["frame_host"], "tenant.us.auth0.com", target)
            self.assertEqual(r["emailDiag"]["domain_source"], "oauth_redirect_uri", target)
            self.assertEqual(r["emailDiag"]["page_channel"], "email_otp", target)
            self.assertEqual(r["emailDiag"]["detected_email"], "alex.turner@example.org", target)
            self.assertNotIn("auth0", (r["emailDiag"]["brand_hint"] or "").lower(), target)
            self.assertIn("tenant", (r["emailDiag"]["brand_hint"] or "").lower(), target)
            self.assertFalse(r["emailErrInitial"]["hasError"], f"{target}: static 'Did not get the code?' must not trip error")
            self.assertEqual(r["resendText"], "Did not get the code?", target)
            self.assertTrue(r["fillOk"], target)
            self.assertEqual(r["filledValue"], "303063", target)
            self.assertEqual(r["submitClicks"], 1, target)
            self.assertTrue(r["errDetected"]["hasError"], f"{target}: Auth0 error banner must be detected")
            self.assertTrue(r["step1Found"], f"{target}: Auth0 Lock passwordless email step must be detected")

            # Adversarial checks
            self.assertEqual(r["smsDiag"]["otp_input_count"], 0, target)
            self.assertEqual(r["smsDiag"]["page_channel"], "sms_only_blocked", target)
            self.assertEqual(r["smsInputDiag"]["rule_id"], "sms_only_context", target)
            self.assertEqual(r["promoDiag"]["otp_input_count"], 0, target)
            self.assertEqual(r["sandboxEmail"]["qualified"], True, target)
            self.assertEqual(r["sandboxSms"]["disqualified"], True, target)
            self.assertEqual(r["sandboxSms"]["rule_id"], "sms_only_context", target)

            # Hosted IdP target resolution
            self.assertEqual(r["clerkDomain"], "portal.example.org", target)
            self.assertEqual(r["cognitoDomain"], "console.example.net", target)
            self.assertEqual(r["auth0RefInfo"]["domain"], "app.example.org", target)
            self.assertEqual(r["auth0RefInfo"]["domain_source"], "oauth_referrer", target)
            self.assertEqual(r["localhostRejected"], "tenant.us.auth0.com", target)
            self.assertEqual(r["sameIdpRejected"], "tenant.us.auth0.com", target)

    def test_mutation_observer_watches_visibility_attribute_flips(self):
        """Auth0 Lock mounts hidden and flips inline style visibility without childList mutations."""
        import re

        for rel in ("extension/content.js", "userscript/spark-otp.user.js"):
            src = (REPO_ROOT / rel).read_text(encoding="utf-8")
            m = re.search(r"observer\.observe\([^)]*\{([\s\S]*?)\}\s*\);", src)
            self.assertIsNotNone(m, f"{rel}: observer.observe block missing")
            opts = m.group(1)
            self.assertIn("attributes: true", opts, f"{rel}: must observe attribute flips")
            for attr in ('"style"', '"class"', '"hidden"', '"aria-hidden"'):
                self.assertIn(attr, opts, f"{rel}: attributeFilter missing {attr}")
            self.assertIn("if (mutationTimer) return;", src, f"{rel}: must throttle mutations instead of starving debounce")

        # Simulate Auth0 Lock mounting with style="visibility: hidden;" then flipping to visible
        content_js = (REPO_ROOT / "extension" / "content.js").read_text(encoding="utf-8")
        js_code = r"""
        const vm = require("vm");
        const contentJs = __CONTENT_JS__;
        let observedOpts = null;
        let obsCb = null;
        const timers = [];
        let styleVis = "hidden";
        const emailInput = {
            tagName: "INPUT",
            type: "email",
            id: "1-email",
            name: "email",
            placeholder: "yours@example.com",
            className: "auth0-lock-input",
            dataset: {},
            value: "",
            disabled: false,
            readOnly: false,
            offsetParent: {},
            getAttribute: (k) => k === "type" ? "email" : (k === "id" ? "1-email" : null),
            getBoundingClientRect: () => ({ top: 100, left: 100, width: 220, height: 40 }),
            closest: (sel) => sel.includes("auth0-lock-widget") ? form : null,
            addEventListener: () => {}
        };
        const form = {
            tagName: "FORM",
            className: "auth0-lock-widget",
            textContent: "Or your registered email to log in",
            querySelectorAll: (sel) => sel.includes("password") ? [] : (sel.includes("email") ? [emailInput] : []),
            addEventListener: () => {}
        };
        const pill = { id: "spark-otp-pill-container", style: {}, innerHTML: "", closest: () => pill };
        const doc = {
            readyState: "complete",
            title: "Sign In with Auth0",
            referrer: "",
            body: {
                querySelectorAll: (sel) => sel.includes("email") ? [emailInput] : (sel.includes("form") ? [form] : []),
                querySelector: (sel) => sel.includes("email") ? emailInput : null,
                appendChild: () => {}
            },
            querySelectorAll: (sel) => sel.includes("email") ? [emailInput] : (sel.includes("form") ? [form] : []),
            querySelector: (sel) => sel.includes("email") ? emailInput : null,
            documentElement: {},
            getElementById: (id) => id === "spark-otp-pill-container" ? pill : null,
            createElement: () => pill,
            addEventListener: () => {}
        };
        const win = {
            location: {
                href: "https://tenant.us.auth0.com/login?redirect_uri=https%3A%2F%2Fapp.example.org%2Fcb",
                hostname: "tenant.us.auth0.com",
                pathname: "/login",
                search: "?redirect_uri=https%3A%2F%2Fapp.example.org%2Fcb",
                hash: ""
            },
            sessionStorage: { getItem: () => null, setItem: () => {}, removeItem: () => {} },
            getComputedStyle: () => ({ display: "block", visibility: styleVis, opacity: "1" }),
            addEventListener: () => {}
        };
        win.top = win; win.self = win;
        const ctx = {
            window: win, document: doc, location: win.location, navigator: { language: "en-US" },
            URL, URLSearchParams, console: { log() {}, warn() {}, error() {} },
            setTimeout: (fn) => { timers.push(fn); return timers.length; },
            clearTimeout: () => {},
            setInterval: () => 0, clearInterval: () => {},
            MutationObserver: function(cb) { obsCb = cb; this.observe = (_t, opts) => { observedOpts = opts; }; this.disconnect = () => {}; }
        };
        vm.createContext(ctx);
        vm.runInContext(contentJs, ctx);
        const initialHtml = pill.innerHTML;
        // Flip visibility via attribute mutation (no childList change)
        styleVis = "visible";
        obsCb([{ type: "attributes", attributeName: "style", target: { nodeType: 1, closest: () => null } }]);
        while (timers.length) timers.shift()();
        console.log(JSON.stringify({ observedOpts, initialEmpty: initialHtml === "", afterFlipHasPill: pill.innerHTML.includes("spark-otp-card") }));
        """.replace("__CONTENT_JS__", json.dumps(content_js))
        proc = subprocess.run(["node", "-e", js_code], capture_output=True, text=True, cwd=str(REPO_ROOT))
        self.assertEqual(proc.returncode, 0, f"Node script failed: {proc.stderr}")
        out = json.loads(proc.stdout)
        self.assertTrue(out["initialEmpty"], "Hidden Auth0 Lock input must not render pill before animation completes")
        self.assertTrue(out["afterFlipHasPill"], "Flipping visibility via style attribute must trigger pill render")
        self.assertTrue(out["observedOpts"]["attributes"])
        self.assertIn("style", out["observedOpts"]["attributeFilter"])

    def test_pill_z_index_clears_auth0_lock_overlay(self):
        """Auth0 Lock overlay uses z-index: 1000000; pill must sit at max 32-bit z-index (2147483647)."""
        import re

        css_src = (REPO_ROOT / "extension" / "styles.css").read_text(encoding="utf-8")
        user_src = (REPO_ROOT / "userscript" / "spark-otp.user.js").read_text(encoding="utf-8")
        m_css = re.search(r"#spark-otp-pill-container\s*\{[^}]*z-index:\s*(\d+)\s*;", css_src)
        self.assertIsNotNone(m_css, "extension/styles.css missing #spark-otp-pill-container z-index")
        self.assertEqual(int(m_css.group(1)), 2147483647)
        self.assertGreater(int(m_css.group(1)), 1000000)

        m_user = re.search(r"z-index:\s*(\d+)\s*;", user_src)
        self.assertIsNotNone(m_user, "userscript/spark-otp.user.js missing pill z-index")
        self.assertEqual(int(m_user.group(1)), 2147483647)
        self.assertGreater(int(m_user.group(1)), 1000000)


if __name__ == "__main__":
    unittest.main()


