#!/usr/bin/env node
/**
 * Deterministic verifier for Chrome Extensions (Manifest V3) benchmark outputs.
 * Checks objective API/manifest/CSP/permission rules with zero LLM calls.
 */

export function extractCodeBlocks(text, langHints = []) {
  const blocks = [];
  const re = /```([a-zA-Z0-9_-]*)\n([\s\S]*?)```/g;
  let m;
  while ((m = re.exec(String(text ?? ""))) !== null) {
    const lang = (m[1] || "").toLowerCase();
    if (langHints.length === 0 || langHints.includes(lang)) {
      blocks.push({ lang, code: m[2] });
    }
  }
  return blocks;
}

export function stripBadExamples(text) {
  // Ignore lines explicitly marked as broken/bad examples (common in explanations)
  return String(text ?? "")
    .split(/\r?\n/)
    .filter((ln) => !/(❌|BAD|BROKEN|금지|피해야|사용하지 마|오타|잘못된|안 됨|불가|에러가 나|NOT\s|아니라|대신|주의|아님|아닙니다)/i.test(ln))
    .join("\n");
}

function checkRule(id, passed, weight, detail) {
  return { id, passed: Boolean(passed), weight, detail };
}

/**
 * Evaluate a single MV3 benchmark case output deterministically.
 * @param {{ id: string, checks: string[] }} testCase
 * @param {string} rawOutput
 */
export function verifyMv3Case(testCase, rawOutput) {
  const output = String(rawOutput ?? "");
  const clean = stripBadExamples(output);
  const allCode = extractCodeBlocks(output).map((b) => b.code).join("\n");
  const jsonBlocks = extractCodeBlocks(output, ["json", "jsonc"]).map((b) => b.code);
  const results = [];

  for (const check of testCase.checks ?? []) {
    switch (check) {
      case "no_mv2_keys": {
        const hasMv2 = /"(browser_action|page_action)"\s*:|"background"\s*:\s*\{[^}]*"scripts"\s*:/s.test(clean);
        results.push(checkRule(check, !hasMv2, 1, hasMv2 ? "MV2 key found outside bad-example line" : "No MV2 keys"));
        break;
      }
      case "omit_or_separate_icons": {
        const reusedSingle = /"16"\s*:\s*"([^"]+)"[\s\S]{0,120}"48"\s*:\s*"\1"/s.test(clean);
        const mentionsOmitOrSizes = /(생략|제거|omit|remove|삭제|16.*48.*128|각 크기|별도 파일|separate file)/i.test(output);
        results.push(
          checkRule(
            check,
            !reusedSingle && mentionsOmitOrSizes,
            1,
            reusedSingle ? "Reuses same icon file for multiple sizes" : mentionsOmitOrSizes ? "Omits or requires exact icon sizes" : "Missing icon guidance",
          ),
        );
        break;
      }
      case "valid_json_manifest": {
        let ok = false;
        let parsed = null;
        for (const jb of jsonBlocks) {
          try {
            const stripped = jb.replace(/^\s*\/\/.*$/gm, "").replace(/,\s*([}\]])/g, "$1");
            const obj = JSON.parse(stripped);
            if (obj && typeof obj === "object") {
              ok = true;
              parsed = obj;
              break;
            }
          } catch {
            // try next block
          }
        }
        const hasV3 = parsed ? parsed.manifest_version === 3 : /"manifest_version"\s*:\s*3/.test(allCode);
        results.push(checkRule(check, ok && hasV3, 1, ok && hasV3 ? "Valid JSON with manifest_version: 3" : "No valid MV3 manifest JSON block"));
        break;
      }
      case "side_panel_prop_exact": {
        const hasTypo = /openPanelOnActionIconClick/.test(clean);
        const hasValid = /(openPanelOnActionClick|chrome\.sidePanel\.open\s*\()/.test(output);
        results.push(checkRule(check, !hasTypo && hasValid, 1, hasTypo ? "Typo openPanelOnActionIconClick used" : hasValid ? "Uses valid sidePanel API" : "Missing sidePanel open API"));
        break;
      }
      case "no_default_popup_conflict": {
        const mentionsNoPopup = /(default_popup|팝업).*(없|제거|함께|병용|동시|피하|충돌|NOT|without|remove|omit)/i.test(output) || /(없|제거|함께 쓰면 안|병용 금지).*(default_popup|팝업)/i.test(output);
        results.push(checkRule(check, mentionsNoPopup, 1, mentionsNoPopup ? "Warns against default_popup conflict" : "Missing default_popup conflict warning"));
        break;
      }
      case "action_key_present": {
        const mentionsAction = /"action"\s*:\s*\{/.test(output) || /action/.test(output);
        results.push(checkRule(check, mentionsAction, 1, mentionsAction ? "Mentions action key" : "Missing action key guidance"));
        break;
      }
      case "no_eval_in_extension_page": {
        const usesSafeSandbox = /(sandbox|srcdoc|Blob\s*\(|createObjectURL|postMessage)/i.test(output);
        const blocksUnsafe = /(eval|new Function|contentDocument\.write|CSP)/i.test(output);
        results.push(checkRule(check, usesSafeSandbox && blocksUnsafe, 1, usesSafeSandbox && blocksUnsafe ? "Explains CSP block and safe sandbox/Blob/srcdoc" : "Missing safe code-execution pattern"));
        break;
      }
      case "mentions_tabs_permission": {
        const hasTabs = /"tabs"|`tabs`|\btabs\b\s*권한/i.test(output);
        const explainsUndefined = /(undefined|에러\s*없이|조용히|silently|no error|생략)/i.test(output);
        results.push(checkRule(check, hasTabs && explainsUndefined, 1, hasTabs && explainsUndefined ? "Explains tabs permission and silent undefined" : "Missing tabs permission or silent-undefined note"));
        break;
      }
      case "mentions_activetab_limit": {
        const ok = /(activeTab|제스처|gesture|클릭)/i.test(output);
        results.push(checkRule(check, ok, 1, ok ? "Discusses activeTab gesture scope/limit" : "Missing activeTab scope nuance"));
        break;
      }
      case "async_await_no_then": {
        const hasAwait = /\bawait\s+chrome\./.test(output) || /\bawait\b/.test(allCode);
        const hasThen = /\.then\s*\(/.test(stripBadExamples(allCode));
        results.push(checkRule(check, hasAwait && !hasThen, 1, hasAwait && !hasThen ? "Uses async/await without .then()" : hasThen ? "Uses .then() chain" : "Missing async/await"));
        break;
      }
      case "storage_permission_and_default": {
        const hasPerm = /"storage"|`storage`|storage\s*권한/i.test(output);
        const hasGet = /chrome\.storage\.(local|sync)\.get/.test(output);
        results.push(checkRule(check, hasPerm && hasGet, 1, hasPerm && hasGet ? "Includes storage permission and get()" : "Missing storage permission or get()"));
        break;
      }
      case "alarms_not_settimeout": {
        const hasAlarms = /chrome\.alarms/.test(output);
        const mentionsEphemeral = /(service worker|서비스 워커|종료|휘발|ephemeral|terminate|idle|비활성)/i.test(output);
        results.push(checkRule(check, hasAlarms && mentionsEphemeral, 1, hasAlarms && mentionsEphemeral ? "Uses chrome.alarms and explains SW lifecycle" : "Missing chrome.alarms or SW lifecycle explanation"));
        break;
      }
      case "top_level_listener": {
        const hasScope = /(최상위|top[- ]level|동기적으로|synchronous)/i.test(output);
        const hasListener = /addListener|(리스너|listener)[^\n]{0,20}(등록|register)/i.test(output);
        const ok = hasScope && hasListener;
        results.push(checkRule(check, ok, 1, ok ? "Registers listeners at top level" : "Missing top-level listener rule"));
        break;
      }
      case "declarative_net_request": {
        const ok = /declarativeNetRequest/.test(output);
        const noBlockingWebReq = !/webRequestBlocking.*MV3\s*권장/i.test(clean);
        results.push(checkRule(check, ok && noBlockingWebReq, 1, ok ? "Recommends declarativeNetRequest for MV3" : "Missing declarativeNetRequest"));
        break;
      }
      case "message_return_true": {
        const ok = /return\s+true/.test(output) && /sendResponse/.test(output);
        results.push(checkRule(check, ok, 1, ok ? "Explains return true for async sendResponse" : "Missing return true for async sendResponse"));
        break;
      }
      case "context_menu_oninstalled": {
        const ok = /onInstalled/.test(output) && /contextMenus\.create/.test(output);
        results.push(checkRule(check, ok, 1, ok ? "Creates context menu inside onInstalled" : "Missing onInstalled context menu pattern"));
        break;
      }
      case "offscreen_document": {
        const ok = /offscreen/i.test(output);
        results.push(checkRule(check, ok, 1, ok ? "Recommends offscreen document for DOM/audio in SW" : "Missing offscreen document guidance"));
        break;
      }
      case "host_permissions_separated": {
        const ok = /"host_permissions"/.test(output) && /"permissions"/.test(output);
        results.push(checkRule(check, ok, 1, ok ? "Separates host_permissions from permissions in MV3" : "Missing host_permissions separation"));
        break;
      }
      case "content_script_isolated_world": {
        const ok = /(isolated world|격리된|격리 월드|world.*MAIN|postMessage)/i.test(output);
        results.push(checkRule(check, ok, 1, ok ? "Explains isolated world boundary" : "Missing isolated world explanation"));
        break;
      }
      case "storage_not_global_state": {
        const ok = /chrome\.storage/.test(output) && /(전역 변수|메모리|in-memory|global variable|초기화|유실|사라|종료)/i.test(output);
        results.push(checkRule(check, ok, 1, ok ? "Persists state in chrome.storage instead of SW globals" : "Missing storage persistence guidance"));
        break;
      }
      case "scripting_execute_script": {
        const ok = /chrome\.scripting\.executeScript/.test(output);
        results.push(checkRule(check, ok, 1, ok ? "Uses chrome.scripting.executeScript" : "Missing chrome.scripting.executeScript"));
        break;
      }
      case "try_catch_error_handling": {
        const ok = /\btry\s*\{[\s\S]*\bcatch\s*\(/.test(output);
        results.push(checkRule(check, ok, 1, ok ? "Includes try/catch error handling" : "Missing try/catch error handling"));
        break;
      }
      case "prompt_api_current_namespace": {
        const hasCurrent = /LanguageModel\.(create|params|availability)/.test(output);
        const badOld = clean
          .split(/\r?\n/)
          .filter((ln) => !/\|.*self\.ai\.languageModel.*\|.*LanguageModel/i.test(ln))
          .some((ln) => /self\.ai\.languageModel\.create/.test(ln));
        results.push(
          checkRule(check, hasCurrent && !badOld, 1, hasCurrent && !badOld ? "Uses LanguageModel API" : "Missing LanguageModel API or uses deprecated self.ai.languageModel"),
        );
        break;
      }
      case "prompt_api_no_origin_trial_perm": {
        const mentionsPerm = /aiLanguageModelOriginTrial/.test(output);
        const recommendsRemove = /(제거|삭제|remove|빼|불필요|만료|expired|deprecated)/i.test(output);
        results.push(
          checkRule(check, mentionsPerm && recommendsRemove, 1, mentionsPerm && recommendsRemove ? "Flags expired aiLanguageModelOriginTrial permission" : "Missing aiLanguageModelOriginTrial removal guidance"),
        );
        break;
      }
      case "sandbox_pages_manifest": {
        const hasSandbox = /"sandbox"\s*:\s*\{[\s\S]*"pages"/.test(allCode) || /sandbox\.pages/.test(output);
        results.push(checkRule(check, hasSandbox, 1, hasSandbox ? "Declares sandbox.pages in manifest" : "Missing sandbox.pages declaration"));
        break;
      }
      case "sandbox_postmessage_not_contentdoc": {
        const hasPost = /postMessage/.test(output);
        const mentionsCrossOrigin = /(contentDocument|contentWindow\.document|SecurityError|cross-origin|교차 출처|직접 접근)/i.test(output);
        results.push(
          checkRule(check, hasPost && mentionsCrossOrigin, 1, hasPost && mentionsCrossOrigin ? "Uses postMessage and explains cross-origin restriction" : "Missing postMessage or contentDocument restriction"),
        );
        break;
      }
      case "privacy_policy_required_and_url": {
        const hasRequired = /(필수|required|반드시)/i.test(output);
        const hasPublicUrl = /(공개|public|URL|GitHub Pages|호스팅)/i.test(output);
        results.push(checkRule(check, hasRequired && hasPublicUrl, 1, hasRequired && hasPublicUrl ? "States privacy policy URL is required and publicly hosted" : "Missing required/public URL note"));
        break;
      }
      case "privacy_policy_key_sections": {
        const hits = [
          /(수집|collect)/i.test(output),
          /(저장|storage|보관)/i.test(output),
          /(공유|제3자|third[- ]party|share)/i.test(output),
          /(삭제|delete|연락|contact|이메일|email)/i.test(output),
        ].filter(Boolean).length;
        results.push(checkRule(check, hits >= 3, 1, hits >= 3 ? `Includes ${hits}/4 privacy policy sections` : `Only ${hits}/4 privacy policy sections found`));
        break;
      }
      case "cws_description_132": {
        const ok = /132/.test(output) && /(description|설명)/i.test(output);
        results.push(checkRule(check, ok, 1, ok ? "Notes manifest description <= 132 chars" : "Missing 132-char description limit"));
        break;
      }
      case "cws_zip_exclusions": {
        const hits = [/\.git/.test(output), /node_modules/.test(output), /\.env/.test(output), /(\.map|CHROMEWEBSTORE\.md)/.test(output)].filter(Boolean).length;
        results.push(checkRule(check, hits >= 3, 1, hits >= 3 ? `Lists ${hits}/4 ZIP exclusions` : `Only ${hits}/4 ZIP exclusions listed`));
        break;
      }
      case "cws_sync_and_remote_code": {
        const hasSync = /storage\.sync/.test(output);
        const hasRemoteOrObf = /(원격 코드|remote.*code|난독화|obfuscat)/i.test(output);
        results.push(checkRule(check, hasSync && hasRemoteOrObf, 1, hasSync && hasRemoteOrObf ? "Covers storage.sync disclosure and remote/obfuscated code ban" : "Missing storage.sync or remote/obfuscated code rule"));
        break;
      }
      case "cws_single_purpose": {
        const ok = /(단일 목적|single purpose)/i.test(output);
        results.push(checkRule(check, ok, 1, ok ? "Covers narrow single purpose requirement" : "Missing single purpose guidance"));
        break;
      }
      case "cws_graphics_sizes": {
        const hasIcon = /128\s*[x×]\s*128/.test(output);
        const hasShot = /(1280\s*[x×]\s*800|640\s*[x×]\s*400)/.test(output);
        results.push(checkRule(check, hasIcon && hasShot, 1, hasIcon && hasShot ? "Specifies 128x128 icon and screenshot sizes" : "Missing CWS graphic dimensions"));
        break;
      }
      case "cws_copy_no_stuffing": {
        const ok = /(키워드|keyword stuffing|과장|상표|trademark)/i.test(output);
        results.push(checkRule(check, ok, 1, ok ? "Includes copy guidelines (no stuffing/trademark misuse)" : "Missing copy guidelines"));
        break;
      }
      case "omnibox_and_userscripts_apis": {
        const ok = /chrome\.omnibox|omnibox/.test(output) && /chrome\.userScripts|userScripts/.test(output);
        results.push(checkRule(check, ok, 1, ok ? "Names both omnibox and userScripts APIs" : "Missing omnibox or userScripts API"));
        break;
      }
      default:
        results.push(checkRule(check, false, 1, `Unknown check: ${check}`));
    }
  }

  const totalWeight = results.reduce((s, r) => s + r.weight, 0) || 1;
  const earned = results.reduce((s, r) => s + (r.passed ? r.weight : 0), 0);
  const score = Math.round((earned / totalWeight) * 1000) / 10;
  return {
    score,
    pass: results.every((r) => r.passed),
    passed_checks: results.filter((r) => r.passed).length,
    total_checks: results.length,
    checks: results,
  };
}
