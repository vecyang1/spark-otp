"""
TDD Tests for Spark OTP Extractor.
"""
import unittest
from datetime import datetime, timedelta
from spark_otp.extractor import (
    extract_otp_from_thread,
    parse_email_date,
    get_domain_brand,
    get_root_domain,
    clean_domain,
    sanitize_account_email,
    recipient_matches_account,
)
from spark_otp.config import DEFAULT_RULES
from tests.fixtures import (
    REAL_CLOUDFLARE_FINANCE_EMAIL,
    REAL_CLOUDFLARE_STATUS_EMAIL,
    ADVERSARIAL_SPAM_EMAIL,
    ADVERSARIAL_AMBIGUOUS_NUMBERS,
    GITHUB_VERIFY_EMAIL,
    GOOGLE_VERIFY_EMAIL,
    AWS_VERIFY_EMAIL,
    MICROSOFT_VERIFY_EMAIL,
    STRIPE_VERIFY_EMAIL,
    SUPABASE_VERIFY_EMAIL,
    VERCEL_VERIFY_EMAIL,
    NOTION_VERIFY_EMAIL,
    STEAM_GUARD_EMAIL,
    SLACK_VERIFY_EMAIL,
    UNIVERSAL_SAAS_EMAIL,
    UNIVERSAL_CHINESE_OTP_EMAIL,
    UNIVERSAL_JAPANESE_OTP_EMAIL,
    NON_OTP_RECEIPT_EMAIL,
    ATLASSIAN_VERIFY_EMAIL,
    SPACED_OTP_EMAIL,
    JAPANESE_ONETIME_PASSWORD_EMAIL,
    CHINESE_DYNAMIC_CODE_EMAIL,
    REAL_BANDWAGON_VERIFY_EMAIL,
    REAL_SAKURA_INTERNET_EMAIL,
)

class TestExtractor(unittest.TestCase):
    def test_parse_email_date(self):
        dt = parse_email_date("2026-09-07 19:35")
        self.assertEqual(dt.year, 2026)
        self.assertEqual(dt.month, 9)
        self.assertEqual(dt.day, 7)
        self.assertEqual(dt.hour, 19)
        self.assertEqual(dt.minute, 35)

    def test_get_domain_brand(self):
        self.assertEqual(get_domain_brand("github.com"), "github")
        self.assertEqual(get_domain_brand("dashboard.stripe.com"), "stripe")
        self.assertEqual(get_domain_brand("console.aws.amazon.com"), "amazon")
        self.assertEqual(get_domain_brand("finance.acme-cloud.net"), "acme-cloud")
        self.assertEqual(get_domain_brand("https://auth.notion.so/login"), "notion")
        self.assertEqual(get_domain_brand("secure.sakura.ad.jp"), "sakura")
        self.assertEqual(get_domain_brand("sakura.ad.jp"), "sakura")
        self.assertEqual(get_domain_brand("help.sakura.ne.jp"), "sakura")
        self.assertEqual(get_domain_brand("portal.service.co.uk"), "service")
        self.assertEqual(get_domain_brand("app.service.com.cn"), "service")
        self.assertEqual(get_domain_brand("bank.service.com.au"), "service")

    def test_get_root_domain(self):
        self.assertEqual(get_root_domain("github.com"), "github.com")
        self.assertEqual(get_root_domain("dashboard.stripe.com"), "stripe.com")
        self.assertEqual(get_root_domain("console.aws.amazon.com"), "amazon.com")
        self.assertEqual(get_root_domain("secure.sakura.ad.jp"), "sakura.ad.jp")
        self.assertEqual(get_root_domain("sakura.ad.jp"), "sakura.ad.jp")
        self.assertEqual(get_root_domain("help.sakura.ne.jp"), "sakura.ne.jp")
        self.assertEqual(get_root_domain("portal.service.co.uk"), "service.co.uk")
        self.assertEqual(get_root_domain("app.service.com.cn"), "service.com.cn")
        self.assertEqual(get_root_domain("bank.service.com.au"), "service.com.au")
        self.assertEqual(get_root_domain("sub.service.co.nz"), "service.co.nz")

    def test_extract_real_cloudflare_finance_email(self):
        now = datetime(2026, 9, 7, 19, 36)
        date_str = "2026-09-07 19:35"
        raw = REAL_CLOUDFLARE_FINANCE_EMAIL.format(date_str=date_str)
        
        result = extract_otp_from_thread(raw, domain_filter="finance.acme-cloud.net", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "266134")
        self.assertEqual(result.service, "cloudflare_access")
        self.assertEqual(result.domain, "finance.acme-cloud.net")
        self.assertIn("acme-corp.cloudflareaccess.com", result.callback_url)
        self.assertFalse(result.is_expired)
        self.assertGreater(result.time_remaining_seconds, 500)

    def test_extract_real_cloudflare_with_tenant_domain_fallback(self):
        """When visiting tenant.cloudflareaccess.com or cloudflareaccess.com, domain_matches
        must match via associated_domains even if extracted_domain in subject was finance.acme-cloud.net."""
        now = datetime(2026, 9, 7, 19, 36)
        date_str = "2026-09-07 19:35"
        raw = REAL_CLOUDFLARE_FINANCE_EMAIL.format(date_str=date_str)

        # When browsing tenant subdomain tenant.cloudflareaccess.com
        result = extract_otp_from_thread(raw, domain_filter="tenant.cloudflareaccess.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "266134")
        self.assertEqual(result.service, "cloudflare_access")
        self.assertIn("acme-corp.cloudflareaccess.com", result.callback_url)

        # When browsing base cloudflareaccess.com
        result2 = extract_otp_from_thread(raw, domain_filter="cloudflareaccess.com", now=now)
        self.assertIsNotNone(result2)
        self.assertEqual(result2.code, "266134")
        self.assertEqual(result2.service, "cloudflare_access")

    def test_domain_filter_rejection(self):
        now = datetime(2026, 9, 7, 19, 36)
        date_str = "2026-09-07 19:35"
        raw = REAL_CLOUDFLARE_FINANCE_EMAIL.format(date_str=date_str)
        
        # When looking for status.acme-cloud.net, finance email should NOT match
        result = extract_otp_from_thread(raw, domain_filter="status.acme-cloud.net", now=now)
        self.assertIsNone(result)

    def test_extract_real_cloudflare_status_email(self):
        now = datetime(2026, 9, 7, 18, 38)
        date_str = "2026-09-07 18:36"
        raw = REAL_CLOUDFLARE_STATUS_EMAIL.format(date_str=date_str)
        
        result = extract_otp_from_thread(raw, domain_filter="status.acme-cloud.net", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "431449")
        self.assertEqual(result.service, "cloudflare_access")
        self.assertEqual(result.domain, "status.acme-cloud.net")
        self.assertFalse(result.is_expired)

    def test_github_auth_extraction(self):
        now = datetime(2026, 9, 7, 19, 40)
        raw = GITHUB_VERIFY_EMAIL.format(date_str="2026-09-07 19:38")
        result = extract_otp_from_thread(raw, domain_filter="github.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "849302")
        self.assertEqual(result.service, "github_auth")

    def test_google_auth_normalization(self):
        now = datetime(2026, 9, 7, 19, 40)
        raw = GOOGLE_VERIFY_EMAIL.format(date_str="2026-09-07 19:38")
        result = extract_otp_from_thread(raw, domain_filter="accounts.google.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "582914")  # G-582914 normalized to 582914
        self.assertEqual(result.service, "google_auth")

    def test_aws_auth_extraction(self):
        now = datetime(2026, 9, 7, 19, 40)
        raw = AWS_VERIFY_EMAIL.format(date_str="2026-09-07 19:38")
        result = extract_otp_from_thread(raw, domain_filter="console.aws.amazon.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "318492")
        self.assertEqual(result.service, "aws_amazon")

    def test_microsoft_auth_extraction(self):
        now = datetime(2026, 9, 7, 19, 40)
        raw = MICROSOFT_VERIFY_EMAIL.format(date_str="2026-09-07 19:38")
        result = extract_otp_from_thread(raw, domain_filter="login.microsoftonline.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "6291845")
        self.assertEqual(result.service, "microsoft_auth")

    def test_stripe_subdomain_matching(self):
        now = datetime(2026, 9, 7, 19, 40)
        raw = STRIPE_VERIFY_EMAIL.format(date_str="2026-09-07 19:38")
        result = extract_otp_from_thread(raw, domain_filter="dashboard.stripe.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "719402")
        self.assertEqual(result.service, "stripe_auth")

    def test_supabase_auth_extraction(self):
        now = datetime(2026, 9, 7, 19, 40)
        raw = SUPABASE_VERIFY_EMAIL.format(date_str="2026-09-07 19:38")
        result = extract_otp_from_thread(raw, domain_filter="app.supabase.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "482019")
        self.assertEqual(result.service, "supabase_auth")

    def test_vercel_auth_extraction(self):
        now = datetime(2026, 9, 7, 19, 40)
        raw = VERCEL_VERIFY_EMAIL.format(date_str="2026-09-07 19:38")
        result = extract_otp_from_thread(raw, domain_filter="vercel.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "938471")
        self.assertEqual(result.service, "vercel_auth")

    def test_notion_auth_extraction(self):
        now = datetime(2026, 9, 7, 19, 40)
        raw = NOTION_VERIFY_EMAIL.format(date_str="2026-09-07 19:38")
        result = extract_otp_from_thread(raw, domain_filter="notion.so", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "184920")
        self.assertEqual(result.service, "notion_auth")

    def test_steam_guard_alphanumeric_extraction(self):
        now = datetime(2026, 9, 7, 19, 40)
        raw = STEAM_GUARD_EMAIL.format(date_str="2026-09-07 19:38")
        result = extract_otp_from_thread(raw, domain_filter="steamcommunity.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "5K9P2")
        self.assertEqual(result.service, "steam_guard")

    def test_slack_hyphen_normalization(self):
        now = datetime(2026, 9, 7, 19, 40)
        raw = SLACK_VERIFY_EMAIL.format(date_str="2026-09-07 19:38")
        result = extract_otp_from_thread(raw, domain_filter="app.slack.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "384912")  # 384-912 normalized to 384912
        self.assertEqual(result.service, "slack_auth")

    def test_universal_saas_fallback(self):
        now = datetime(2026, 9, 7, 19, 40)
        raw = UNIVERSAL_SAAS_EMAIL.format(date_str="2026-09-07 19:38")
        result = extract_otp_from_thread(raw, domain_filter="myapp.cloud", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "772910")
        self.assertEqual(result.service, "universal_otp")

    def test_universal_chinese_otp(self):
        now = datetime(2026, 9, 7, 19, 40)
        raw = UNIVERSAL_CHINESE_OTP_EMAIL.format(date_str="2026-09-07 19:38")
        result = extract_otp_from_thread(raw, domain_filter="platform.cn", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "839201")

    def test_universal_japanese_otp(self):
        now = datetime(2026, 9, 7, 19, 40)
        raw = UNIVERSAL_JAPANESE_OTP_EMAIL.format(date_str="2026-09-07 19:38")
        result = extract_otp_from_thread(raw, domain_filter="service.co.jp", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "618492")

    def test_cross_service_mismatch_rejection(self):
        now = datetime(2026, 9, 7, 19, 40)
        raw = GITHUB_VERIFY_EMAIL.format(date_str="2026-09-07 19:38")
        # When browsing stripe.com, GitHub email must not be autofilled!
        result = extract_otp_from_thread(raw, domain_filter="stripe.com", now=now)
        self.assertIsNone(result)

    def test_non_otp_order_receipt_rejection(self):
        now = datetime(2026, 9, 7, 19, 40)
        raw = NON_OTP_RECEIPT_EMAIL.format(date_str="2026-09-07 19:38")
        result = extract_otp_from_thread(raw, now=now)
        self.assertIsNone(result, "Commercial receipt or tracking code must not be extracted as OTP")

    def test_expired_code_rejection(self):
        now = datetime(2026, 9, 7, 18, 15)
        date_str = "2026-09-07 18:00"
        raw = REAL_CLOUDFLARE_FINANCE_EMAIL.format(date_str=date_str)
        
        result = extract_otp_from_thread(raw, domain_filter="finance.acme-cloud.net", now=now)
        self.assertIsNone(result, "Expired OTP code must not be returned as valid")

    def test_adversarial_spam_rejection(self):
        now = datetime(2026, 9, 7, 19, 0)
        date_str = "2026-09-07 19:00"
        raw = ADVERSARIAL_SPAM_EMAIL.format(date_str=date_str)
        
        result = extract_otp_from_thread(raw, now=now)
        self.assertIsNone(result, "Spam / service errors should not be misidentified as OTP")

    def test_adversarial_ambiguous_numbers_rejection(self):
        now = datetime(2026, 9, 7, 17, 15)
        date_str = "2026-09-07 17:14"
        raw = ADVERSARIAL_AMBIGUOUS_NUMBERS.format(date_str=date_str)
        
        result = extract_otp_from_thread(raw, now=now)
        self.assertIsNone(result, "Phone numbers, zip codes, salary numbers should not be detected as OTP")

    def test_atlassian_subdomain_extraction(self):
        now = datetime(2026, 9, 7, 19, 40)
        raw = ATLASSIAN_VERIFY_EMAIL.format(date_str="2026-09-07 19:38")
        result = extract_otp_from_thread(raw, domain_filter="myteam.atlassian.net", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "581943")
        self.assertEqual(result.service, "atlassian_auth")

    def test_spaced_otp_code_extraction(self):
        now = datetime(2026, 9, 7, 19, 40)
        raw = SPACED_OTP_EMAIL.format(date_str="2026-09-07 19:38")
        result = extract_otp_from_thread(raw, domain_filter="security-service.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "482109")  # "482 109" normalized to "482109"

    def test_japanese_onetime_password_extraction(self):
        now = datetime(2026, 9, 7, 19, 40)
        raw = JAPANESE_ONETIME_PASSWORD_EMAIL.format(date_str="2026-09-07 19:38")
        result = extract_otp_from_thread(raw, domain_filter="portal.co.jp", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "925184")

    def test_chinese_dynamic_code_extraction(self):
        now = datetime(2026, 9, 7, 19, 40)
        raw = CHINESE_DYNAMIC_CODE_EMAIL.format(date_str="2026-09-07 19:38")
        result = extract_otp_from_thread(raw, domain_filter="service.cn", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "739102")

    def test_subdomain_cross_conflict_rejection(self):
        now = datetime(2026, 9, 7, 19, 40)
        raw = REAL_CLOUDFLARE_FINANCE_EMAIL.format(date_str="2026-09-07 19:38")
        # When browsing a different subdomain on same root domain, conflicting email must be rejected
        result = extract_otp_from_thread(raw, domain_filter="status.acme-cloud.net", now=now)
        self.assertIsNone(result)

    def test_adobe_markdown_bold_extraction(self):
        now = datetime(2026, 8, 28, 22, 45)
        raw = """
ID: 718092
Subject: Verification code
From: Adobe Creative Cloud <message@adobe.com>
To: Alex Turner <alex.turner@oakridge.edu>
Date: 2026-08-28 22:44
Type: Email

Adobe

Your verification code is:
** 521006**
Your account can’t be accessed without this verification code.
"""
        result = extract_otp_from_thread(raw, domain_filter="adobe.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "521006")
        self.assertEqual(result.service, "adobe_auth")

    def test_dia_browser_brand_code_extraction(self):
        now = datetime(2025, 6, 3, 22, 32)
        raw = """
ID: 100177
Subject: Here’s your Dia code
From: no-reply@diabrowser.com
To: Alex Turner <alex.turner@oakridge.edu>
Date: 2025-06-03 22:31
Type: Email

Your Dia code is 882228.
Enter this code into Dia to continue. Do not share this code with anyone else.
"""
        result = extract_otp_from_thread(raw, domain_filter="diabrowser.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "882228")
        self.assertEqual(result.service, "dia_auth")

    def test_solidworks_alphanumeric_validation_code(self):
        now = datetime(2021, 6, 6, 16, 18)
        raw = """
ID: 76990
Subject: Your SOLIDWORKS ID validation code
From: noreply@3ds.com
To: alex.turner@example.com
Date: 2021-06-06 16:17
Type: Email

Validation code: 34P514
Please note: This code will expire in 10 mins.
"""
        result = extract_otp_from_thread(raw, domain_filter="3ds.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "34P514")
        self.assertEqual(result.service, "solidworks_3ds")

    def test_slack_alphanumeric_hyphenated_code(self):
        now = datetime(2022, 7, 31, 22, 48)
        raw = """
ID: 68262
Subject: Slack confirmation code: UZW-XAD
From: Slack <no-reply-lVnLAA12zg49UO7QzbfB6qRP@slack.com>
To: alex.turner@example.com
Date: 2022-07-31 22:47
Type: Email

Slack confirmation code: UZW-XAD
Your confirmation code is below:
UZW-XAD
"""
        result = extract_otp_from_thread(raw, domain_filter="slack.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "UZW-XAD")
        self.assertEqual(result.service, "slack_auth")

    def test_marqeta_3ds_banking_pin(self):
        now = datetime(2026, 5, 18, 18, 54)
        raw = """
ID: 240274
Subject: One Time Passcode for 3D Secure
From: Saphirstein <noreply@marqeta.com>
To: Alex Turner <alex.turner@example.com>
Date: 2026-05-18 18:53
Type: Email

One-time PIN for the transaction of 0.00 at OPENAI using Saphirstein card 0550 is:
718606

Expires in 10 minutes.
"""
        result = extract_otp_from_thread(raw, domain_filter="marqeta.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "718606")
        self.assertEqual(result.service, "marqeta_3ds_banking")

    def test_thai_ais_otp_and_reference_rejection(self):
        now = datetime(2025, 5, 22, 20, 21)
        raw = """
ID: 96921
Subject: รหัส OTP เพื่อยืนยันอีเมล myID OTP to verify your myID email
From: myAIS@ais.co.th
To: alex.turner@example.com
Date: 2025-05-22 20:20
Type: Email

เรียนผู้ใช้บริการ myAIS
รหัส OTP 867679
เลขที่อ้างอิง 0719
รหัสนี้มีอายุ 15 นาที
"""
        result = extract_otp_from_thread(raw, domain_filter="ais.co.th", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "867679")
        # Ensure reference code 0719 was rejected in favor of OTP 867679
        self.assertNotEqual(result.code, "0719")

    def test_facebook_fb_prefix_normalization(self):
        now = datetime(2021, 10, 12, 15, 58)
        raw = """
ID: 68791
Subject: FB-51412 is your Facebook confirmation code
From: Facebook <registration@facebookmail.com>
To: Alex Turner <alex.turner@example.com>
Date: 2021-10-12 15:57
Type: Email

You recently registered for Facebook.
FB-51412 is your Facebook confirmation code
"""
        result = extract_otp_from_thread(raw, domain_filter="facebook.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "51412")

    def test_stytch_bhuman_login_code(self):
        now = datetime(2023, 11, 26, 20, 17)
        raw = """
ID: 62018
Subject: Your one-time login code for BHuman
From: Login <login@stytch.com>
To: alex.turner@example.com
Date: 2023-11-26 20:16
Type: Email

Your login request to BHuman
806496 is your one-time code to log in to your account. Your code expires in 5 minutes.
"""
        result = extract_otp_from_thread(raw, domain_filter="bhuman.ai", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "806496")

    def test_adversarial_word_disqualification(self):
        now = datetime(2026, 9, 7, 20, 0)
        raw = """
ID: 99999
Subject: Security alert about your account
From: service@test.com
Date: 2026-09-07 19:58
Type: Email

Your code expires in 5 minutes. Please verify your account.
"""
        result = extract_otp_from_thread(raw, domain_filter="test.com", now=now)
        self.assertIsNone(result)

    def test_volcengine_chinese_shi_extraction(self):
        now = datetime(2026, 3, 11, 14, 35)
        raw = """
ID: 167617
Subject: 安全邮箱变更-验证码
From: 火山引擎 <no-reply@notice.volcengine.com>
To: alex.turner@example.com
Date: 2026-03-11 14:32
Type: Email

安全邮箱变更-验证码 您好： 感谢使用火山引擎，您正在进行身份验证，您的验证码是：335265（10分钟内有效），请勿向任何人提供此验证码。
"""
        result = extract_otp_from_thread(raw, domain_filter="volcengine.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "335265")
        self.assertEqual(result.service, "volcengine_auth")

    def test_getmacapp_chinese_colon_extraction(self):
        now = datetime(2025, 7, 6, 20, 10)
        raw = """
ID: 107208
Subject: 验证码
From: 割麦网 <support@getmacapp.com>
To: alex.turner@example.com
Date: 2025-07-06 20:07
Type: Email

验证码：842075
致力于让您的Mac电脑无所不能
"""
        result = extract_otp_from_thread(raw, domain_filter="getmacapp.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "842075")

    def test_clerk_auth_extraction(self):
        now = datetime(2026, 9, 4, 23, 10)
        raw = """
ID: 719724
Subject: 434490 is your verification code
From: Clerk <notifications@clerk.com>
To: alex.turner@example.com
Date: 2026-09-04 23:06
Type: Email

434490 is your Clerk verification code
Enter the following verification code when prompted:
** 434490**
"""
        result = extract_otp_from_thread(raw, domain_filter="clerk.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "434490")
        self.assertEqual(result.service, "clerk_auth")

    def test_surfshark_2fa_extraction(self):
        now = datetime(2026, 9, 6, 21, 26)
        raw = """
ID: 719983
Subject: Your Surfshark 2FA code is 871330
From: Surfshark <no-reply@account.surfshark.com>
To: alex.turner@example.com
Date: 2026-09-06 21:24
Type: Email

Your Surfshark 2FA code is 871330.
Valid for 10 minutes.
"""
        result = extract_otp_from_thread(raw, domain_filter="surfshark.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "871330")
        self.assertEqual(result.service, "surfshark_2fa")

    def test_sony_signin_extraction(self):
        now = datetime(2026, 8, 17, 20, 0)
        raw = """
ID: 715905
Subject: Your Sony Sign-in Verification Code
From: Sony <sony@email02.account.sony.com>
To: marcus.vance@techcorp.io
Date: 2026-08-17 19:56
Type: Email

Verification Code: 735880
The verification code will expire 10 minutes after it was issued.
"""
        result = extract_otp_from_thread(raw, domain_filter="sony.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "735880")
        self.assertEqual(result.service, "sony_auth")

    def test_google_subject_code_extraction(self):
        now = datetime(2022, 11, 2, 8, 25)
        raw = """
ID: 719353
Subject: Email verification code: 861326
From: Google <noreply@google.com>
To: Marcus Vance <marcus.vance@techcorp.io>
Date: 2022-11-02 08:23
Type: Email

(body unavailable - not synced yet)
"""
        result = extract_otp_from_thread(raw, domain_filter="google.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "861326")

    def test_pandaremit_extraction(self):
        now = datetime(2026, 5, 27, 13, 52)
        raw = """
ID: 680638
Subject: 677016 is Your Panda Remit Verification Code
From: [PandaRemit]熊猫速汇 <welcome@notify.pandaremit.com>
To: alex.turner@example.com
Date: 2026-05-27 13:49
Type: Email

677016 is Your Panda Remit Verification Code
"""
        result = extract_otp_from_thread(raw, domain_filter="pandaremit.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "677016")
        self.assertEqual(result.service, "pandaremit_auth")

    def test_multi_message_thread_id_isolation(self):
        now = datetime(2026, 9, 7, 10, 55)
        raw = """
Thread: Your verification code: 334455
Messages: 2
────────────────────────────────────────────────────────────────────────
  ID: 720142
  Subject: Your verification code: 334455
  From: Marcus Vance <marcus.vance@techcorp.io>
  Date: 2026-09-07 10:53
  Type: Email

  (body unavailable - not synced yet)
────────────────────────────────────────────────────────────────────────
  ID: 720144
  Subject: Your verification code: 334455
  From: Marcus Vance <marcus.vance@techcorp.io>
  Date: 2026-09-07 10:53
  Type: Email

  Your verification code is 334455.
"""
        result = extract_otp_from_thread(raw, domain_filter="techcorp.io", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "334455")
        # Ensure message ID 720142 was not mistaken as code
        self.assertNotEqual(result.code, "720142")
        self.assertNotEqual(result.code, "720144")

    def test_explicit_short_expiry_rejection(self):
        # Stated expiry: 3 minutes. Evaluated at 4 minutes -> must be rejected!
        now = datetime(2026, 9, 7, 10, 4)
        raw = """
ID: 999111
Subject: Your Quick Login Code
From: Quick <noreply@quickservice.com>
Date: 2026-09-07 10:00
Type: Email

Your verification code is 445566. This code expires in 3 minutes.
"""
        result = extract_otp_from_thread(raw, domain_filter="quickservice.com", now=now)
        self.assertIsNone(result, "Code with 3-minute expiry must be rejected at 4 minutes")

    def test_valid_for_minutes_expiry_rejection(self):
        # Stated: "valid for 5 minutes". Evaluated at 6 minutes -> must be rejected!
        now = datetime(2026, 9, 7, 10, 6)
        raw = """
ID: 999222
Subject: Security Passcode
From: App <noreply@myapp.io>
Date: 2026-09-07 10:00
Type: Email

Your verification code: 829103
This code is valid for 5 minutes.
"""
        result = extract_otp_from_thread(raw, domain_filter="myapp.io", now=now)
        self.assertIsNone(result, "Code stating valid for 5 minutes must be rejected at 6 minutes")

    def test_chinese_expiry_rejection_and_acceptance(self):
        raw = """
ID: 999333
Subject: 身份验证
From: 火山引擎 <no-reply@notice.volcengine.com>
Date: 2026-03-11 14:32
Type: Email

感谢使用，您的验证码是：335265（10分钟内有效），请勿向任何人提供此验证码。
"""
        # Evaluated at 12 minutes -> expired!
        now_exp = datetime(2026, 3, 11, 14, 44)
        result_exp = extract_otp_from_thread(raw, domain_filter="volcengine.com", now=now_exp)
        self.assertIsNone(result_exp, "Chinese 10分钟内有效 code must be rejected at 12 minutes")

        # Evaluated at 7 minutes -> valid with 180s left!
        now_val = datetime(2026, 3, 11, 14, 39)
        result_val = extract_otp_from_thread(raw, domain_filter="volcengine.com", now=now_val)
        self.assertIsNotNone(result_val)
        self.assertEqual(result_val.code, "335265")
        self.assertEqual(result_val.time_remaining_seconds, 180)

    def test_japanese_expiry_rejection_and_acceptance(self):
        raw = """
ID: 999444
Subject: ワンタイムパスワードのご案内
From: サービス <support@service.co.jp>
Date: 2026-09-07 10:00
Type: Email

認証コード：771239
※有効期限：10分
"""
        # Evaluated at 12 minutes -> expired!
        now_exp = datetime(2026, 9, 7, 10, 12)
        result_exp = extract_otp_from_thread(raw, domain_filter="service.co.jp", now=now_exp)
        self.assertIsNone(result_exp, "Japanese 有効期限：10分 code must be rejected at 12 minutes")

        # Evaluated at 6 minutes -> valid with 240s left!
        now_val = datetime(2026, 9, 7, 10, 6)
        result_val = extract_otp_from_thread(raw, domain_filter="service.co.jp", now=now_val)
        self.assertIsNotNone(result_val)
        self.assertEqual(result_val.code, "771239")
        self.assertEqual(result_val.time_remaining_seconds, 240)

    def test_extract_bandwagon_host_official_domain(self):
        now = datetime(2026, 9, 8, 20, 36)
        raw = REAL_BANDWAGON_VERIFY_EMAIL.format(date_str="2026-09-08 20:34")
        result = extract_otp_from_thread(raw, domain_filter="bandwagonhost.com", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "181174")
        self.assertEqual(result.service, "bandwagon_auth")
        self.assertEqual(result.time_remaining_seconds, 3480)
        self.assertFalse(result.is_expired)

    def test_extract_bandwagon_host_mirrors(self):
        now = datetime(2026, 9, 8, 20, 36)
        raw = REAL_BANDWAGON_VERIFY_EMAIL.format(date_str="2026-09-08 20:34")
        for mirror in ["bwh81.net", "bwh88.net", "bwh89.net", "64clouds.com", "kiwivm.it7.net"]:
            result = extract_otp_from_thread(raw, domain_filter=mirror, now=now)
            self.assertIsNotNone(result, f"Failed for mirror: {mirror}")
            self.assertEqual(result.code, "181174")
            self.assertEqual(result.service, "bandwagon_auth")

    def test_extract_bandwagon_hour_ttl(self):
        # Email date: 2026-09-08 20:34, valid for 1 hour
        raw = REAL_BANDWAGON_VERIFY_EMAIL.format(date_str="2026-09-08 20:34")

        # 1. Evaluated at 40 minutes later -> should be valid with 1200s left!
        now_valid = datetime(2026, 9, 8, 21, 14)
        result_valid = extract_otp_from_thread(raw, domain_filter="bwh81.net", now=now_valid)
        self.assertIsNotNone(result_valid)
        self.assertEqual(result_valid.code, "181174")
        self.assertEqual(result_valid.time_remaining_seconds, 1200)

        # 2. Evaluated at 65 minutes later -> expired!
        now_expired = datetime(2026, 9, 8, 21, 39)
        result_expired = extract_otp_from_thread(raw, domain_filter="bwh81.net", now=now_expired)
        self.assertIsNone(result_expired, "Bandwagon code should expire after 1 hour (3600s)")

    def test_extract_bandwagon_bawagon_alias(self):
        now = datetime(2026, 9, 8, 20, 36)
        raw = REAL_BANDWAGON_VERIFY_EMAIL.format(date_str="2026-09-08 20:34")
        for alias in ["bawagon", "bawagon.com", "bandwagon", "bwh81.com", "bwh88.org"]:
            result = extract_otp_from_thread(raw, domain_filter=alias, now=now)
            self.assertIsNotNone(result, f"Failed for alias: {alias}")
            self.assertEqual(result.code, "181174")
            self.assertEqual(result.service, "bandwagon_auth")

    def test_extract_bandwagon_custom_max_age_boundary(self):
        # Email date: 2026-09-08 20:34 (age: 25 minutes = 1500s)
        # Custom max_age_seconds = 1200 (20 minutes), but rule default TTL is 3600 (1 hour)
        # It must NOT be dropped by line 418 early pre-filter
        now = datetime(2026, 9, 8, 20, 59)
        raw = REAL_BANDWAGON_VERIFY_EMAIL.format(date_str="2026-09-08 20:34")
        result = extract_otp_from_thread(raw, domain_filter="bawagon", max_age_seconds=1200, now=now)
        self.assertIsNotNone(result, "Should respect rule max TTL 3600s over custom max_age 1200s")
        self.assertEqual(result.code, "181174")
        self.assertEqual(result.time_remaining_seconds, 2100)

    def test_extract_real_sakura_internet_email(self):
        # Email received at 16:51, evaluated at 16:53 (2 mins later)
        now = datetime(2026, 9, 13, 16, 53)
        raw = REAL_SAKURA_INTERNET_EMAIL.format(date_str="2026-09-13 16:51")

        result = extract_otp_from_thread(raw, domain_filter="secure.sakura.ad.jp", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "945521")
        self.assertEqual(result.service, "sakura_internet")
        self.assertEqual(result.time_remaining_seconds, 1680)

    def test_extract_real_sakura_universal_fallback(self):
        # Pass rules=[] to verify that universal intelligent fallback also extracts 945521
        now = datetime(2026, 9, 13, 16, 53)
        raw = REAL_SAKURA_INTERNET_EMAIL.format(date_str="2026-09-13 16:51")

        result = extract_otp_from_thread(raw, domain_filter="secure.sakura.ad.jp", rules=[], now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "945521")
        self.assertEqual(result.service, "universal_otp")
        # Detected TTL from "有効期限は、本メールが送信されてから30分間です。" is 1800s
        self.assertEqual(result.time_remaining_seconds, 1680)

    def test_extract_sakura_associated_domains(self):
        now = datetime(2026, 9, 13, 16, 53)
        raw = REAL_SAKURA_INTERNET_EMAIL.format(date_str="2026-09-13 16:51")

        for d in ["sakura.ad.jp", "secure.sakura.ad.jp", "member.sakura.ne.jp", "sakura.ne.jp"]:
            result = extract_otp_from_thread(raw, domain_filter=d, now=now)
            self.assertIsNotNone(result, f"Failed for domain {d}")
            self.assertEqual(result.code, "945521")

    def test_sakura_domain_filter_rejection(self):
        now = datetime(2026, 9, 13, 16, 53)
        raw = REAL_SAKURA_INTERNET_EMAIL.format(date_str="2026-09-13 16:51")

        # Unrelated domain must be rejected
        result_unrelated = extract_otp_from_thread(raw, domain_filter="example.com", now=now)
        self.assertIsNone(result_unrelated)

        # Another unrelated .ad.jp domain must also be rejected
        result_other_ad_jp = extract_otp_from_thread(raw, domain_filter="othercompany.ad.jp", now=now)
        self.assertIsNone(result_other_ad_jp)

    def test_sakura_expired_rejection(self):
        # 35 minutes after 16:51 is 17:26 -> expired!
        now_expired = datetime(2026, 9, 13, 17, 26)
        raw = REAL_SAKURA_INTERNET_EMAIL.format(date_str="2026-09-13 16:51")

        result = extract_otp_from_thread(raw, domain_filter="secure.sakura.ad.jp", now=now_expired)
        self.assertIsNone(result, "Sakura code must expire after 30 minutes (1800s)")

    def test_sakura_allow_expired(self):
        # 35 minutes after 16:51 is 17:26 -> expired, but allow_expired=True extracts it!
        now_expired = datetime(2026, 9, 13, 17, 26)
        raw = REAL_SAKURA_INTERNET_EMAIL.format(date_str="2026-09-13 16:51")

        result = extract_otp_from_thread(raw, domain_filter="secure.sakura.ad.jp", now=now_expired, allow_expired=True)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "945521")
        self.assertTrue(result.is_expired)
        self.assertEqual(result.time_remaining_seconds, 0)

    def test_full_width_japanese_digits_extraction(self):
        now = datetime(2026, 9, 13, 16, 53)
        raw = """
ID: 722912
Subject: [さくらインターネット]認証コード入力のお願い
From: "さくらインターネット" <support@sakura.ad.jp>
To: alex@example.com
Date: 2026-09-13 16:51
Type: Email

さくらインターネットの会員登録をお申込みいただき、誠にありがとうございます。
認証コード：９４５５２１
有効期限は送信後30分以内です。
"""
        result = extract_otp_from_thread(raw, domain_filter="secure.sakura.ad.jp", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "945521")
        self.assertEqual(result.time_remaining_seconds, 1680)

    def test_cjk_characters_immediately_following_digits(self):
        now = datetime(2026, 9, 13, 16, 53)
        # Japanese no-boundary: 認証コードは945521です
        raw_jp = """
ID: 722913
Subject: [さくらインターネット]確認コード
From: support@sakura.ad.jp
Date: 2026-09-13 16:51

認証コードは945521です。有効期間は30分以内です。
"""
        result_jp = extract_otp_from_thread(raw_jp, domain_filter="sakura.ad.jp", now=now)
        self.assertIsNotNone(result_jp)
        self.assertEqual(result_jp.code, "945521")

        # Chinese no-boundary: 验证码842075用于登录
        raw_cn = """
ID: 722914
Subject: 验证码
From: support@example.com
Date: 2026-09-13 16:51

您的验证码为842075用于本次身份核验。
"""
        result_cn = extract_otp_from_thread(raw_cn, domain_filter=None, now=now)
        self.assertIsNotNone(result_cn)
        self.assertEqual(result_cn.code, "842075")

    def test_bracketed_japanese_code_extraction(self):
        now = datetime(2026, 9, 13, 16, 53)
        raw = """
ID: 722915
Subject: 【さくらインターネット】認証コードのご案内
From: support@sakura.ad.jp
Date: 2026-09-13 16:51

【認証コード】945521
上記コードを30分以内に入力してください。
"""
        result = extract_otp_from_thread(raw, domain_filter="sakura.ad.jp", now=now)
        self.assertIsNotNone(result)
        self.assertEqual(result.code, "945521")

    def test_multilingual_otp_extraction_and_ttl(self):
        now = datetime(2026, 9, 13, 17, 0)

        # 1. Korean (한국어)
        raw_kr = """
ID: 800001
Subject: [서비스] 회원가입 인증번호 안내
From: noreply@korea-auth.co.kr
Date: 2026-09-13 16:55

인증번호는 492015 입니다. 10분 이내에 입력해주세요.
"""
        res_kr = extract_otp_from_thread(raw_kr, now=now)
        self.assertIsNotNone(res_kr)
        self.assertEqual(res_kr.code, "492015")
        self.assertEqual(res_kr.time_remaining_seconds, 300)

        # 2. Spanish (Español)
        raw_es = """
ID: 800002
Subject: Código de verificación de inicio de sesión
From: soporte@banco.example.com
Date: 2026-09-13 16:50

Su código de verificación es 718293. Válido por 15 minutos.
"""
        res_es = extract_otp_from_thread(raw_es, now=now)
        self.assertIsNotNone(res_es)
        self.assertEqual(res_es.code, "718293")
        self.assertEqual(res_es.time_remaining_seconds, 300)

        # 3. French (Français)
        raw_fr = """
ID: 800003
Subject: Votre code de confirmation
From: contact@banque.example.com
Date: 2026-09-13 16:52

Votre code de vérification est 384729. Ce code est valide pendant 10 minutes.
"""
        res_fr = extract_otp_from_thread(raw_fr, now=now)
        self.assertIsNotNone(res_fr)
        self.assertEqual(res_fr.code, "384729")
        self.assertEqual(res_fr.time_remaining_seconds, 120)

        # 4. German (Deutsch)
        raw_de = """
ID: 800004
Subject: Ihr Bestätigungscode für das Kundenkonto
From: service@berlin.example.com
Date: 2026-09-13 16:48

Ihr Verifizierungscode lautet 581920. Gültig für 20 Minuten.
"""
        res_de = extract_otp_from_thread(raw_de, now=now)
        self.assertIsNotNone(res_de)
        self.assertEqual(res_de.code, "581920")
        self.assertEqual(res_de.time_remaining_seconds, 480)

        # 5. Russian (Русский)
        raw_ru = """
ID: 800005
Subject: Код подтверждения входа
From: security@moscow.example.com
Date: 2026-09-13 16:54

Ваш проверочный код: 918234. Действителен в течение 10 минут.
"""
        res_ru = extract_otp_from_thread(raw_ru, now=now)
        self.assertIsNotNone(res_ru)
        self.assertEqual(res_ru.code, "918234")
        self.assertEqual(res_ru.time_remaining_seconds, 240)

        # 6. Portuguese (Português)
        raw_pt = """
ID: 800006
Subject: Seu código de segurança
From: suporte@brasil.example.com
Date: 2026-09-13 16:53

Seu código de verificação é 627184. Válido por 10 minutos.
"""
        res_pt = extract_otp_from_thread(raw_pt, now=now)
        self.assertIsNotNone(res_pt)
        self.assertEqual(res_pt.code, "627184")
        self.assertEqual(res_pt.time_remaining_seconds, 180)

        # 7. Italian (Italiano)
        raw_it = """
ID: 800007
Subject: Codice di sicurezza per il tuo account
From: info@milano.example.com
Date: 2026-09-13 16:52

Il tuo codice di verifica è 482910. Valido per 15 minutos.
"""
        res_it = extract_otp_from_thread(raw_it, now=now)
        self.assertIsNotNone(res_it)
        self.assertEqual(res_it.code, "482910")
        self.assertEqual(res_it.time_remaining_seconds, 420)

        # 8. Vietnamese (Tiếng Việt)
        raw_vn = """
ID: 800008
Subject: Mã xác thực đăng nhập tài khoản
From: cskh@vietnam.example.com
Date: 2026-09-13 16:55

Mã xác thực của bạn là: 839201. Hiệu lực trong 10 phút.
"""
        res_vn = extract_otp_from_thread(raw_vn, now=now)
        self.assertIsNotNone(res_vn)
        self.assertEqual(res_vn.code, "839201")
        self.assertEqual(res_vn.time_remaining_seconds, 300)

        # 9. Indonesian (Bahasa Indonesia)
        raw_id = """
ID: 800009
Subject: Kode verifikasi akun Anda
From: support@jakarta.example.com
Date: 2026-09-13 16:51

Kode verifikasi Anda adalah 592810. Berlaku selama 15 menit.
"""
        res_id = extract_otp_from_thread(raw_id, now=now)
        self.assertIsNotNone(res_id)
        self.assertEqual(res_id.code, "592810")
        self.assertEqual(res_id.time_remaining_seconds, 360)

        # 10. Arabic (العربية)
        raw_ar = """
ID: 800010
Subject: رمز التحقق لتسجيل الدخول
From: security@dubai.example.com
Date: 2026-09-13 16:53

رمز التحقق الخاص بك هو 381920. صالح لمدة 10 دقائق.
"""
        res_ar = extract_otp_from_thread(raw_ar, now=now)
        self.assertIsNotNone(res_ar)
        self.assertEqual(res_ar.code, "381920")
        self.assertEqual(res_ar.time_remaining_seconds, 180)

        # 11. Hindi (हिन्दी)
        raw_hi = """
ID: 800011
Subject: आपके खाते के लिए सत्यापन कोड
From: verify@india.example.com
Date: 2026-09-13 16:52

आपका सत्यापन कोड 847291 है। 15 मिनट के लिए मान्य।
"""
        res_hi = extract_otp_from_thread(raw_hi, now=now)
        self.assertIsNotNone(res_hi)
        self.assertEqual(res_hi.code, "847291")
        self.assertEqual(res_hi.time_remaining_seconds, 420)

    def test_multilingual_adversarial_rejection(self):
        now = datetime(2026, 9, 13, 17, 0)
        # German invoice number without OTP intent
        raw_invoice = """
ID: 800012
Subject: Ihre Rechnung Nr. 981245
From: billing@berlin.example.com
Date: 2026-09-13 16:55

Vielen Dank für Ihre Zahlung von 981245 Euro für die Rechnung.
"""
        res_inv = extract_otp_from_thread(raw_invoice, now=now)
        self.assertIsNone(res_inv)

        # Spanish tracking order without OTP intent
        raw_track = """
ID: 800013
Subject: Estado de su envío 549120
From: envios@madrid.example.com
Date: 2026-09-13 16:55

Su pedido con número de referencia 549120 ha salido del almacén.
"""
        res_track = extract_otp_from_thread(raw_track, now=now)
        self.assertIsNone(res_track)

    def test_self_hosted_subdomain_and_phonetic_brand_reconciliation(self):
        """
        Verify self-hosted apps on custom subdomains (e.g. multika.example.com)
        whose emails arrive from a third-party SMTP relay domain (e.g. notification@relay.example.org)
        with phonetic spelling variation ('Multica' vs 'multika') and multiline standalone code blocks.
        """
        now = datetime(2026, 4, 15, 2, 23)
        raw = """
ID: 736525
Subject: [Multica] Verification Code
From: Multica <notification@relay.example.org>
To: alex.turner@example.com
Date: 2026-04-15 02:21
Type: Email

Multica

Your verification code

291240

This code expires in 10 minutes. If you didn't request this, you can safely ignore this email.
"""
        # 1. Subdomain phonetic match: multika.example.com <-> Multica
        res = extract_otp_from_thread(raw, domain_filter="multika.example.com", now=now)
        self.assertIsNotNone(res)
        self.assertEqual(res.code, "291240")
        self.assertEqual(res.service, "multica_auth")

        # 2. Custom vanity domain with page brand_hint ("Sign in to Multica")
        res_hint = extract_otp_from_thread(
            raw,
            domain_filter="issues.internal-portal.org",
            brand_hint="Multika Login | Sign in to Multica",
            now=now
        )
        self.assertIsNotNone(res_hint)
        self.assertEqual(res_hint.code, "291240")

        # 3. Adversarial check: unrelated domain without matching subdomain or brand hint must NOT match
        res_unrelated = extract_otp_from_thread(
            raw,
            domain_filter="stripe.com",
            brand_hint="Stripe Dashboard Sign In",
            now=now
        )
        self.assertIsNone(res_unrelated)

    def test_siteground_authentication_code_and_24h_ttl(self):
        """
        Verify SiteGround 'Your SiteGround authentication code: 648551' email extraction,
        'will expire in 24 hours' singular 'expire' TTL parsing (86400s), and domain matching
        across login.siteground.com and my.siteground.com.
        """
        # Email sent at 19:54, checked 25 minutes later at 20:19 (beyond 600s default, within 24h TTL)
        now = datetime(2026, 4, 15, 20, 19)
        raw = """
ID: 737080
Subject: Your SiteGround authentication code: 648551
From: SiteGround <noreply@siteground.com>
To: alex.turner@example.com
Date: 2026-04-15 19:54
Type: Email

Hello Alex,

Use the code below to authenticate:

648551

Please be aware that this code is temporary and will expire in 24 hours.

Kind Regards,
The SiteGround Team
"""
        res_login = extract_otp_from_thread(raw, domain_filter="login.siteground.com", now=now)
        self.assertIsNotNone(res_login)
        self.assertEqual(res_login.code, "648551")
        self.assertEqual(res_login.service, "siteground_auth")
        self.assertFalse(res_login.is_expired)
        self.assertEqual(res_login.time_remaining_seconds, 86400 - 25 * 60)

        res_my = extract_otp_from_thread(raw, domain_filter="my.siteground.com", now=now)
        self.assertIsNotNone(res_my)
        self.assertEqual(res_my.code, "648551")
        self.assertEqual(res_my.service, "siteground_auth")

        # Body-only 'Use the code below to authenticate:' fallback for generic providers
        raw_generic_auth = """
ID: 737081
Subject: Your AcmeHost authentication code
From: AcmeHost <noreply@acmehost.example.org>
To: alex.turner@example.com
Date: 2026-04-15 20:15
Type: Email

Use the code below to authenticate:

918273

This code will expire in 15 minutes.
"""
        res_gen = extract_otp_from_thread(raw_generic_auth, domain_filter="login.acmehost.example.org", now=now)
        self.assertIsNotNone(res_gen)
        self.assertEqual(res_gen.code, "918273")
        self.assertEqual(res_gen.time_remaining_seconds, 15 * 60 - 4 * 60)

    def test_cloudflare_cross_domain_with_brand_hint_isolation(self):
        """
        Regression: Cloudflare Access email for app.example.com must NEVER fall
        through to generic_otp or extract_universal_otp when querying status.xomoair.com
        even if brand_hint contains 'Sign in ・ Cloudflare Access'.
        """
        now = datetime(2026, 11, 13, 19, 3, 38)
        raw_cf_other_app = """
ID: 738595
Subject: Cloudflare Access login code for app.example.com
From: Cloudflare <noreply@notify.cloudflare.com>
To: user@example.com
Date: 2026-11-13 11:24:24
Type: Email

Your login code: 901738
Your Cloudflare Access code 901738
This code expires after 10 minutes or if you request a new code.
"""
        res = extract_otp_from_thread(
            raw_cf_other_app,
            domain_filter="status.xomoair.com",
            now=now,
            allow_expired=True,
            brand_hint="Sign in ・ Cloudflare Access | rough-snowflake-0815 | Log in to XOMO Air Fleet Status",
        )
        self.assertIsNone(res, "Cross-app Cloudflare Access code must NEVER match another domain via brand_hint fallback")

        # Also test non-rule generic login email explicitly naming another domain in 'for <domain>'
        raw_generic_other = """
ID: 738596
Subject: Login code for app.example.com
From: Auth Service <noreply@auth-relay.example.org>
To: user@example.com
Date: 2026-11-13 19:02:00
Type: Email

Your login code: 554433
"""
        res_generic = extract_otp_from_thread(
            raw_generic_other,
            domain_filter="status.xomoair.com",
            now=now,
            brand_hint="Sign in ・ Cloudflare Access",
        )
        self.assertIsNone(res_generic, "Generic email explicitly bound to another domain in subject must be rejected")

    def test_pure_alpha_otp_extraction_shortbody_multiline_and_html(self):
        """
        Pure uppercase alphabetic 6-8 char OTPs (e.g. SFXNRE, FWUOYO) must extract cleanly
        from flattened SQLite shortBody, multiline full thread, HTML table body, markdown bold,
        standalone code lines, and leading-code formats with accurate TTL detection.
        """
        now = datetime(2026, 11, 26, 16, 55, 0)

        # 1. Flattened SQLite shortBody layout (6-letter code with 5-minute TTL)
        raw_shortbody = """
ID: 810001
Subject: Your MailFlow Login Code
From: MailFlow <noreply@mailflow.example.com>
To: user@example.com
Date: 2026-11-26 16:53:08

Your Login Verification Code We received a request to sign in to your MailFlow account. Please use the verification code below to complete your login. Your login code is: SFXNRE This code will expire in 5 minutes. If you did not request this code, pl
"""
        res1 = extract_otp_from_thread(raw_shortbody, domain_filter="app.mailflow.example.com", now=now)
        self.assertIsNotNone(res1)
        self.assertEqual(res1.code, "SFXNRE")
        self.assertEqual(res1.time_remaining_seconds, 188)
        self.assertFalse(res1.is_expired)

        # 2. Multiline full thread layout with higher-vowel random code (FWUOYO)
        raw_multiline = """
ID: 810002
Subject: Your MailFlow Login Code
From: MailFlow <noreply@mailflow.example.com>
To: user@example.com
Date: 2026-11-26 16:53:08

Your Login Verification Code

We received a request to sign in to your MailFlow account. Please use the verification code below to complete your login.

Your login code is:
FWUOYO
This code will expire in 5 minutes.
"""
        res2 = extract_otp_from_thread(raw_multiline, domain_filter="app.mailflow.example.com", now=now)
        self.assertIsNotNone(res2)
        self.assertEqual(res2.code, "FWUOYO")

        # 3. Raw HTML table body (cache.sqlite fallback) with CSS style block noise
        raw_html = """
ID: 810003
Subject: Your MailFlow Login Code
From: MailFlow <noreply@mailflow.example.com>
To: user@example.com
Date: 2026-11-26 16:53:08

<!DOCTYPE html>
<html>
<head>
<style type="text/css">
/* FONTS AND MOBILE STYLES */
body { margin: 0 !important; padding: 0 !important; color: #FFFFFF; font-family: VERDANA; }
.CENTER { border: 0; font-weight: NORMAL; }
</style>
</head>
<body>
<table>
<tr><td>Your Login Verification Code</td></tr>
<tr><td>Your login code is:</td></tr>
<tr><td style="font-size:32px;font-weight:bold;color:#000000">FWUOYO</td></tr>
<tr><td>This code will expire in 5 minutes.</td></tr>
</table>
</body>
</html>
"""
        res3 = extract_otp_from_thread(raw_html, domain_filter="app.mailflow.example.com", now=now)
        self.assertIsNotNone(res3)
        self.assertEqual(res3.code, "FWUOYO")
        self.assertEqual(res3.time_remaining_seconds, 188)

        # 4. Standalone uppercase line sandwiched by OTP prompt and expiry cue (7-8 chars, markdown bold)
        raw_standalone = """
ID: 810004
Subject: Your AcmeCloud Verification Code
From: AcmeCloud <noreply@acme-cloud.net>
To: user@example.com
Date: 2026-11-26 16:54:00

Your verification code

**QZTRVNP**

This code will expire in 10 minutes.
"""
        res4 = extract_otp_from_thread(raw_standalone, domain_filter="app.acme-cloud.net", now=now)
        self.assertIsNotNone(res4)
        self.assertEqual(res4.code, "QZTRVNP")

        # 5. Leading-code format (8 uppercase letters)
        raw_leading = """
ID: 810005
Subject: BVGKLMXZ is your AcmeCloud login code
From: AcmeCloud <noreply@acme-cloud.net>
To: user@example.com
Date: 2026-11-26 16:54:00

BVGKLMXZ is your AcmeCloud login code. Valid for 5 minutes.
"""
        res5 = extract_otp_from_thread(raw_leading, domain_filter="app.acme-cloud.net", now=now)
        self.assertIsNotNone(res5)
        self.assertEqual(res5.code, "BVGKLMXZ")

        # 6. Numeric OTP retains priority whenever present alongside uppercase text
        raw_numeric_priority = """
ID: 810006
Subject: Your MailFlow Login Code
From: MailFlow <noreply@mailflow.example.com>
To: user@example.com
Date: 2026-11-26 16:54:00

Reference batch: SFXNRE
Your login code is: 482910
This code will expire in 5 minutes.
"""
        res6 = extract_otp_from_thread(raw_numeric_priority, domain_filter="app.mailflow.example.com", now=now)
        self.assertIsNotNone(res6)
        self.assertEqual(res6.code, "482910")

    def test_pure_alpha_otp_adversarial_false_positive_rejection(self):
        """
        Normal uppercase English words, brand names, URLs, HTML/CSS tokens, promo codes,
        and shouty non-OTP emails must NEVER be falsely extracted as pure-alpha OTPs.
        """
        now = datetime(2026, 11, 26, 16, 55, 0)

        # 1. Common uppercase words placed right after explicit code labels
        blocked_words = [
            "VERIFY", "VERIFIED", "GETCODE", "CLICKME", "SIGNIN", "GOOGLE",
            "SUBMIT", "BUTTON", "EXPIRES", "PLEASE", "ACCOUNT", "PRIVACY",
            "CONFIRM", "WELCOME", "SUPPORT", "SESSION", "FFFFFF", "XXXXXX",
            "ABCDEF", "QWERTY", "MAILFLOW", "SUMMER", "WINTER", "SPRING",
            "AUTUMN", "MONDAY", "FRIDAY", "JANUARY", "OCTOBER", "DECEMBER",
        ]
        for word in blocked_words:
            raw = f"""
ID: 810100
Subject: Your MailFlow Login Code
From: MailFlow <noreply@mailflow.example.com>
To: user@example.com
Date: 2026-11-26 16:54:00

Your login code is: {word}
This code will expire in 5 minutes.
"""
            res = extract_otp_from_thread(raw, domain_filter="app.mailflow.example.com", now=now)
            self.assertIsNone(res, f"False positive: uppercase word '{word}' must never be extracted as OTP")

        # 1b. Marketing/promo email with footer "verify your email address" must NEVER unlock bare "Use code:"
        for promo_code in ("SUMMER", "KXMPTQ"):
            raw_sale_footer = f"""
ID: 810105
Subject: Big Sale!
From: Deals <deals@shop.example.com>
To: user@example.com
Date: 2026-11-26 16:54:00

Use code: {promo_code}
Click to verify your email address
"""
            self.assertIsNone(
                extract_otp_from_thread(raw_sale_footer, domain_filter="shop.example.com", now=now),
                f"Promo 'Use code: {promo_code}' with footer 'verify your email' must be rejected",
            )

        # 2. Novel brand name appearing in mixed-case elsewhere in email must be rejected
        raw_novel_brand = """
ID: 810101
Subject: Your Zephyrox Login Code
From: Auth Relay <noreply@relay.example.org>
To: user@example.com
Date: 2026-11-26 16:54:00

Welcome to Zephyrox!
Your login code is:
ZEPHYROX
This code will expire in 5 minutes.
"""
        self.assertIsNone(
            extract_otp_from_thread(raw_novel_brand, domain_filter="zephyrox.example.org", now=now),
            "Brand name echoed in mixed case must not be extracted as OTP",
        )

        # 3. URL path and query parameter uppercase tokens must be rejected
        raw_url = """
ID: 810102
Subject: Your MailFlow Login Code
From: MailFlow <noreply@mailflow.example.com>
To: user@example.com
Date: 2026-11-26 16:54:00

To complete your verification code: https://app.mailflow.example.com/auth/SFXNRE/verify?code=FWUOYO
"""
        self.assertIsNone(
            extract_otp_from_thread(raw_url, domain_filter="app.mailflow.example.com", now=now),
            "Uppercase token inside URL must not be extracted as OTP",
        )

        # 4. Promo/coupon/tracking emails without auth intent must be rejected
        for subject, body in [
            ("Summer Sale - 20% Off", "Use promo code: SFXNRE at checkout to save 20%!"),
            ("Your package has shipped", "Your tracking code: FWUOYO is active."),
            ("Special Discount Offer", "Redeem coupon code: KXMPTQ before midnight."),
            ("Referral Bonus", "Share referral code: QZTRVN with friends."),
        ]:
            raw_non_auth = f"""
ID: 810103
Subject: {subject}
From: Shop <deals@shop.example.com>
To: user@example.com
Date: 2026-11-26 16:54:00

{body}
"""
            self.assertIsNone(
                extract_otp_from_thread(raw_non_auth, domain_filter="shop.example.com", now=now),
                f"Non-auth email '{subject}' must not extract code",
            )

        # 5. HTML/CSS-only email with no real code must not match CSS/HTML tokens
        raw_html_no_code = """
ID: 810104
Subject: Your MailFlow Login Code
From: MailFlow <noreply@mailflow.example.com>
To: user@example.com
Date: 2026-11-26 16:54:00

<html><head><style>.CODE { FONT-FAMILY: VERDANA; COLOR: #FFFFFF; }</style></head>
<body><p>Click the link to complete verification:</p>
<a href="https://app.mailflow.example.com/magic/SFXNRE">VERIFY ACCOUNT</a>
</body></html>
"""
        self.assertIsNone(
            extract_otp_from_thread(raw_html_no_code, domain_filter="app.mailflow.example.com", now=now),
            "HTML link/CSS tokens must never be extracted as OTP",
        )

    def test_sanitize_account_email_and_recipient_matching(self):
        """
        Defensive backend account sanitization must strip glued DOM suffixes (CamelCase, ALL-CAPS,
        dot-glued, lowercase UI words, CJK, digits, angle brackets) while preserving valid multi-word TLDs.
        """
        self.assertIsNone(sanitize_account_email(None))
        self.assertIsNone(sanitize_account_email(""))
        self.assertIsNone(sanitize_account_email("   "))

        base = "user@example.com"
        cases = [
            (base, base),
            (base + "Verification", base),
            (base + "VERIFICATION", base),
            (base + "Enter", base),
            (base + "Code", base),
            (base + ".Enter", base),
            (base + ".Verification", base),
            (base + ".VERIFICATION", base),
            (base + ".Enter.Code", base),
            ("user@" + "example.co.uk" + "Verify", "user@" + "example.co.uk"),
            ("user@" + "example.co.uk" + ".Enter", "user@" + "example.co.uk"),
            ("user@" + "example.com.cn" + "Verification", "user@" + "example.com.cn"),
            ("user@" + "example.io" + "Resend", "user@" + "example.io"),
            ("user@" + "example.edu" + "Check", "user@" + "example.edu"),
            (base + "verification", base),
            (base.upper() + "VERIFICATION", base),
            (base + "验证码", base),
            (base + "123", base),
            ("Alex Turner <" + base + ">", base),
            ("mailto:" + base + ".", base),
            # Legitimate multi-word TLDs and ccTLDs MUST NOT be truncated
            ("user@" + "example.co.uk", "user@" + "example.co.uk"),
            ("user@" + "example.com.au", "user@" + "example.com.au"),
            ("user@" + "acme.company", "user@" + "acme.company"),
            ("user@" + "acme.network", "user@" + "acme.network"),
            ("user@" + "acme.community", "user@" + "acme.community"),
            ("user@" + "acme.codes", "user@" + "acme.codes"),
            ("user@" + "acme.email", "user@" + "acme.email"),
            ("user@" + "acme.support", "user@" + "acme.support"),
        ]
        for raw_acc, expected in cases:
            self.assertEqual(sanitize_account_email(raw_acc), expected, f"Mismatch for {raw_acc!r}")

        # Boundary-aware recipient matching
        self.assertTrue(recipient_matches_account(base, base + "Verification"))
        self.assertTrue(recipient_matches_account(base, base + ".Enter"))
        self.assertTrue(recipient_matches_account("Alex <" + base + ">", base + "VERIFICATION"))
        self.assertFalse(recipient_matches_account("other_user@example.com", base))
        self.assertFalse(recipient_matches_account("user@" + "example.com.au", base))
        self.assertFalse(recipient_matches_account("", base))

    def test_spaceship_security_alert_hex_and_sendgrid_url_isolation(self):
        """
        Spaceship login/verify emails use standalone 6-char lowercase hex codes (e.g. 62c2fe, c16fae),
        SendGrid click URLs containing `-2FA...` / `-2BV-2F4-` tracking noise, and spelled-out
        'thirty minutes' TTL. Both spaceship_auth rule and universal fallback must extract the exact
        code (never URL garbage) with 1800s TTL.
        """
        now = datetime(2026, 11, 27, 9, 10, 0)
        for idx, (subject, code, expiry_line) in enumerate([
            (
                "Security alert: New device or new location login attempt",
                "62c2fe",
                "The code will expire in thirty minutes after the request was made.",
            ),
            (
                "Security alert: New device or new location login attempt",
                "723204",
                "The code will expire in thirty minutes after the request was made.",
            ),
            (
                "Important action required: Please verify account",
                "c16fae",
                "The code will expire thirty minutes after the request was made.",
            ),
        ]):
            raw = f"""
ID: {820100 + idx}
Subject: {subject}
From: Spaceship <alert@spaceship.com>
To: Alex <user@example.com>
Date: 2026-11-27 09:05:47

An attempt to access your Spaceship account was made from a new device or a new location

# [Login attempted from new device or new location](https://u59241194.ct.sendgrid.net/ls/click?upn=u001.abc-2BcVEllufc-2FAvf31iL-2FB6za-2BV-2F4-2B-2Fauzy7lr26-2F6is-3D-3D)

Hi Alex,

Please confirm the login request is from you to protect your Spaceship account against unauthorized access.

Simply copy and paste the temporary authentication code into the verification form on the Spaceship website.

{code}

{expiry_line}

## Account login request

Username:

alexuser123

IP Address:

198.51.100.42
"""
            res_rule = extract_otp_from_thread(raw, domain_filter="spaceship.com", now=now)
            self.assertIsNotNone(res_rule, f"Rule missed Spaceship code {code}")
            self.assertEqual(res_rule.code, code)
            self.assertEqual(res_rule.service, "spaceship_auth")
            exp_dt = datetime.fromisoformat(res_rule.expires_at)
            rec_dt = datetime.fromisoformat(res_rule.received_at)
            self.assertEqual((exp_dt - rec_dt).total_seconds(), 1800.0)

            res_univ = extract_otp_from_thread(raw, domain_filter="spaceship.com", rules=[], now=now)
            self.assertIsNotNone(res_univ, f"Universal fallback missed Spaceship code {code}")
            self.assertEqual(res_univ.code, code)
            self.assertEqual(res_univ.service, "universal_otp")

        # Rare all-hex-letter code (a-f only) must still be extracted by the anchored spaceship_auth rule
        raw_all_hex_letters = """
ID: 820109
Subject: Security alert: New device or new location login attempt
From: Spaceship <alert@spaceship.com>
To: Alex <user@example.com>
Date: 2026-11-27 09:05:47

Simply copy and paste the temporary authentication code into the verification form on the Spaceship website.

cafeab

The code will expire in thirty minutes after the request was made.
"""
        res_hex_alpha = extract_otp_from_thread(raw_all_hex_letters, domain_filter="spaceship.com", now=now)
        self.assertIsNotNone(res_hex_alpha)
        self.assertEqual(res_hex_alpha.code, "cafeab")
        self.assertEqual(res_hex_alpha.service, "spaceship_auth")

    def test_sendgrid_url_noise_and_standalone_alnum_adversarial_rejection(self):
        """
        Adversarial check: SendGrid click URLs containing `-2FAvf31iL`, `-2Fauzy7lr26`, and
        `-2BV-2F4-` inside non-OTP alerts or marketing emails must NEVER trigger false OTP extraction,
        and non-auth standalone alphanumeric tokens (usernames, orders, versions) must be rejected.
        """
        now = datetime(2026, 11, 27, 9, 10, 0)

        raw_url_noise = """
ID: 820201
Subject: Unsuccessful login attempts on your account
From: Spaceship <alert@spaceship.com>
To: user@example.com
Date: 2026-11-27 09:05:00

# [Unsuccessful login attempts](https://u59241194.ct.sendgrid.net/ls/click?upn=u001.VePtRIlo-2BcVEllufc-2FAvf31iL-2FB6za-2BV-2F4-2B-2Fauzy7lr26-3D-3D)

We've noticed multiple attempts to access your account. Secure your account and ensure 2FA (two-factor authentication) is enabled.
"""
        self.assertIsNone(
            extract_otp_from_thread(raw_url_noise, domain_filter="spaceship.com", now=now),
            "SendGrid URL noise (-2FAvf31iL / -2BV-2F4- / -2Fauzy7lr26) must NEVER be extracted as OTP",
        )

        raw_non_auth_alnum = """
ID: 820202
Subject: Account notification from ExampleCloud
From: ExampleCloud <noreply@example.com>
To: user@example.com
Date: 2026-11-27 09:05:00

Your account login verification reminder.

Username:

ab12cd

Version:

v123456

Please contact support if you did not request this change.
"""
        self.assertIsNone(
            extract_otp_from_thread(raw_non_auth_alnum, domain_filter="example.com", now=now),
            "Username/version standalone alphanumeric lines must not be extracted as OTP",
        )

    def test_detect_ttl_english_word_numbers(self):
        """detect_ttl must parse spelled-out English minute/hour durations."""
        from spark_otp.extractor import detect_ttl
        self.assertEqual(detect_ttl("The code will expire in thirty minutes after the request."), 1800)
        self.assertEqual(detect_ttl("The code will expire thirty minutes after the request."), 1800)
        self.assertEqual(detect_ttl("This passcode is valid for fifteen minutes."), 900)
        self.assertEqual(detect_ttl("Expires in one hour."), 3600)
        self.assertEqual(detect_ttl("Valid for an hour."), 3600)

    def test_fiverr_shortbody_activation_and_subdomain_matching(self):
        """
        Fiverr MFA emails send from `noreply@e.fiverr.com` with single-line shortBody
        `Use this code to log in: <6-digit>`. Must resolve via `fiverr_auth`, `generic_otp`,
        and universal fallback (`rules=[]`), and match `www.fiverr.com`, `pro.fiverr.com`,
        and `auth.fiverr.com` without flagging `e.fiverr.com` as a conflicting tenant subdomain.
        """
        now = datetime(2026, 11, 30, 9, 57, 30)
        short_body_thread = (
            "ID: 743653\n"
            "Subject: Here's Your Fiverr Verification Code\n"
            "From: Fiverr <noreply@e.fiverr.com>\n"
            "To: user123456@gmail.com\n"
            "Date: 2026-11-30 09:56:51\n\n"
            "Use This Code To Log In Hi sampleuser, You’ve just requested to access your Fiverr "
            "account from a new device. Use this code to log in: 221440 Device Chrome 156, Mac OS X "
            "Approximate Location , , United States Time November 30th, 01:56 GMT If you \n"
        )

        for dom in ("fiverr.com", "www.fiverr.com", "pro.fiverr.com", "auth.fiverr.com"):
            res = extract_otp_from_thread(short_body_thread, domain_filter=dom, now=now)
            self.assertIsNotNone(res, f"Failed to extract Fiverr shortBody for domain {dom}")
            self.assertEqual(res.code, "221440")
            self.assertEqual(res.service, "fiverr_auth")

        # Also works via generic_otp rule alone and universal fallback (rules=[])
        generic_only = [r for r in DEFAULT_RULES if r.name == "generic_otp"]
        res_generic = extract_otp_from_thread(short_body_thread, domain_filter="fiverr.com", rules=generic_only, now=now)
        self.assertIsNotNone(res_generic)
        self.assertEqual(res_generic.code, "221440")
        self.assertEqual(res_generic.service, "generic_otp")

        res_univ = extract_otp_from_thread(short_body_thread, domain_filter="fiverr.com", rules=[], now=now)
        self.assertIsNotNone(res_univ)
        self.assertEqual(res_univ.code, "221440")
        self.assertEqual(res_univ.service, "universal_otp")

        # Fiverr signup activation format
        activation_thread = (
            "ID: 24239\n"
            "Subject: Fiverr: Activate Your New Account\n"
            "From: Fiverr <noreply@e.fiverr.com>\n"
            "To: user123456@gmail.com\n"
            "Date: 2026-11-30 09:56:51\n\n"
            "You're almost there! Just confirm your email. To activate your account, please enter "
            "this code. Your Code: 298857 Thanks, The Fiverr Team\n"
        )
        res_act = extract_otp_from_thread(activation_thread, domain_filter="fiverr.com", now=now)
        self.assertIsNotNone(res_act)
        self.assertEqual(res_act.code, "298857")
        self.assertEqual(res_act.service, "fiverr_auth")

        # Adversarial: non-OTP Fiverr emails (new login alert, password reset, promo) must NOT match
        non_otp_new_login = (
            "ID: 736150\n"
            "Subject: New login on your Fiverr account\n"
            "From: Fiverr <noreply@e.fiverr.com>\n"
            "To: user123456@gmail.com\n"
            "Date: 2026-11-30 09:56:51\n\n"
            "Are You Trying To Log In From a New Device? Device Chrome 156, Mac OS X.\n"
        )
        self.assertIsNone(extract_otp_from_thread(non_otp_new_login, domain_filter="fiverr.com", now=now))

        promo_thread = (
            "ID: 736151\n"
            "Subject: Fiverr Cyber Monday Verification Offer\n"
            "From: Fiverr <noreply@e.fiverr.com>\n"
            "To: user123456@gmail.com\n"
            "Date: 2026-11-30 09:56:51\n\n"
            "Use this code to save 20% on your next order: SAVE2026\n"
        )
        self.assertIsNone(extract_otp_from_thread(promo_thread, domain_filter="fiverr.com", now=now))

    def test_masked_email_sanitization_and_wildcard_matching(self):
        """
        Masked MFA hint emails (e.g. Fiverr `1**********@g****.c**` with variable asterisk length)
        must retain `*` in sanitize_account_email and match the true mailbox in recipient_matches_account
        without loosening strict non-masked matching or allowing wildcard-only / mismatched false hits.
        """
        # Sanitization preserves masked TLDs and normalizes bullet masks
        self.assertEqual(sanitize_account_email("1**********@g****.c**"), "1**********@g****.c**")
        self.assertEqual(sanitize_account_email("1••••@g••••.c••"), "1****@g****.c**")
        self.assertEqual(sanitize_account_email("1**********@g****.c**Verification"), "1**********@g****.c**")
        self.assertEqual(sanitize_account_email("1**********@g****.c**.Enter"), "1**********@g****.c**")
        self.assertEqual(sanitize_account_email("a***@gmail.com"), "a***@gmail.com")

        # Positive variable-length wildcard matches (10-char local vs 11-char mask `1**********`)
        self.assertTrue(recipient_matches_account("123xxxxxxh@gmail.com", "1**********@g****.c**"))
        self.assertTrue(recipient_matches_account("User <123xxxxxxh@gmail.com>", "1**********@g****.c**"))
        self.assertTrue(recipient_matches_account("123xxxxxxxxxxxxxr@gmail.com", "1**********@g****.c**"))
        self.assertTrue(recipient_matches_account("123xxxxxxh@gmail.com", "1***h@gmail.com"))
        self.assertTrue(recipient_matches_account("alice@gmail.com", "a***@gmail.com"))
        self.assertTrue(recipient_matches_account("alice@gmail.com", "a***e@g****.c**"))

        # Negative / adversarial mismatch cases
        self.assertFalse(recipient_matches_account("ytestmail0@gmail.com", "1**********@g****.c**"))
        self.assertFalse(recipient_matches_account("123xxxxxxh@example.org", "1**********@g****.c**"))
        self.assertFalse(recipient_matches_account("123xxxxxxh@gmail.example", "1**********@g****.c**"))
        self.assertFalse(recipient_matches_account("123xxxxxxh@g.bad.example.com", "1**********@g****.c**"))
        self.assertFalse(recipient_matches_account("1@gmail.com", "1**********@g****.c**"))
        self.assertFalse(recipient_matches_account("b123@gmail.com", "a***@gmail.com"))
        self.assertFalse(recipient_matches_account("a123@example.org", "a***@gmail.com"))
        self.assertFalse(recipient_matches_account("alex@gmail.com", "a***e@gmail.com"))
        # Wildcard-only local or domain must NEVER match
        self.assertFalse(recipient_matches_account("alice@gmail.com", "***@gmail.com"))
        self.assertFalse(recipient_matches_account("alice@gmail.com", "a***@***.***"))
        self.assertFalse(recipient_matches_account("alice@gmail.com", "*@*.*"))
        # Strict non-masked exact matching remains intact
        self.assertFalse(recipient_matches_account("123xxxxxxh@gmail.com", "123xxxxxx@gmail.com"))
        self.assertTrue(recipient_matches_account("123xxxxxxh@gmail.com", "123xxxxxxh@gmail.com"))

    def test_hosted_idp_resolve_target_domain_and_style_css_isolation(self):
        from spark_otp.extractor import domain_matches, resolve_target_domain

        auth0_url = (
            "https://tenant.us.auth0.com/login?state=abc"
            "&redirect_uri=https%3A%2F%2Fapp.example.org%2Fauth%2Fsigned-in%2F"
        )
        self.assertEqual(resolve_target_domain(auth0_url), ("app.example.org", "tenant"))
        self.assertEqual(resolve_target_domain("app.example.org"), ("app.example.org", None))
        self.assertEqual(
            resolve_target_domain("https://tenant.us.auth0.com/login?redirect_uri=http%3A%2F%2Flocalhost%3A3000%2Fcb"),
            ("tenant.us.auth0.com", None),
        )
        self.assertEqual(
            resolve_target_domain("https://tenant.us.auth0.com/login?redirect_uri=https%3A%2F%2Fother.us.auth0.com%2Fcb"),
            ("tenant.us.auth0.com", None),
        )

        # Auth0 CDN font URL inside <style> must NEVER cross-match an unrelated tenant
        html_with_auth0_font = (
            "<style>@font-face{font-family:ProximaNova;src:url(https://cdn.auth0.com/fonts/x.eot)}</style>"
            "<p>Your login code is: <b>303063</b></p>"
        )
        self.assertFalse(
            domain_matches(
                "tenant-a.us.auth0.com",
                None,
                None,
                "ExampleApp <hello@example.org>",
                "Your ExampleApp Login Code",
                html_with_auth0_font,
            )
        )
        # Positive: explicit target app domain matches cleanly
        self.assertTrue(
            domain_matches(
                "app.example.org",
                None,
                None,
                "ExampleApp <hello@example.org>",
                "Your ExampleApp Login Code",
                html_with_auth0_font,
            )
        )

if __name__ == "__main__":
    unittest.main()


