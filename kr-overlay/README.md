# KR overlay (lumilumi486 포크 전용 보강)

이 포크는 원작자 저장소 [ddojuki-creator/dot-abyss-korean](https://github.com/ddojuki-creator/dot-abyss-korean)을
그대로 따라가면서, 이 폴더의 보강분만 그 위에 덧씌웁니다. 원작자 파일을 손으로 고치지 않습니다.

## 구조

| 경로 | 내용 |
| --- | --- |
| `additions/*.json` | 보강 번역. **원작자 번역을 덮어씀**(2026-12-12부터 우선순위: user_r18 > 이 보강 > 원작자 > 원문). 고유명사·게임 용어는 원작자 표기에 맞춰 둠 |
| `novels/<스토리ID>.json` | 스토리 대사 `{원문: 한국어}`. additions와 같이 원작자 값을 덮어씀. 원작자 파일이 없는 새 스토리는 `translations/novels/<스토리ID>/ko_KR.json`을 새로 만듦(성인 장면은 다루지 않음) |
| `novel_overrides/<스토리ID>.json` | 원작자 스토리 대사를 **고치는** 항목 `{원문: {from, to}}`. 캐릭터 말투 살리기, 일본어 줄바꿈 위치에 맞춘 줄바꿈 등. overrides와 같이 원작자 값이 바뀌면 적용하지 않고 CONFLICT 보고. 성인 장면은 다루지 않음 |
| `user_r18/` | 사용자가 다른 곳에서 받아 온 성인 장면 번역(이 보강 작성자가 쓰거나 고치지 않음). 원작자 값을 **대체**: `novels/<스토리ID>.json` 대사, `meta.json` 제목·줄거리. 넣을 때 기계적으로만 보정: 번역문에서 `<user>`가 '주인공'으로 바뀐 줄은 `<user>` 복원, 「司令官殿」의 '사령관님'은 '사령관공'(용어 통일), 「娼婦」의 '매춘부'는 '창녀'(사용자 요청 통일 — meta.json term_replace로 게임 전체에 적용: 화자 이름·제목·스토리 포함), 기호만 있는 줄은 제외 |
| `overrides.json` | 원작자 번역을 **고치는** 항목(품질 수정). 고칠 당시의 원작자 값(`from`)을 함께 기록 |
| `tools/apply_overlay.py` | 위 두 가지를 `translations/`에 적용 |
| `tools/manifest.py` | `npm run manifest`와 같은 해시로 manifest 재생성 (원본 해시 재현 검증 완료) |
| `tools/extract_missing.py` | 게임 데이터(.dat)에서 번역 없는 원문 집계 |
| `tools/check_pairs.py` | 태그·변수·줄바꿈·일본어 잔존 검사 |
| `sync-upstream.sh` | 원작자 최신본을 받아 그대로 가져온 뒤 이 보강을 다시 적용 (매시간 자동, 아래 참고) |
| `verify.sh` | 커밋 전 관문: 태그·변수 검사, 원작자 검사기(원작자보다 문제가 늘면 실패), 원작자 원본에서 재현 |
| `font_safe.json` + `tools/font_safe.py` | 스토리 한글 폰트(MaplestoryKR SDF)에 없는 기호(・〜—ー。、전각 공백 등)를 폰트에 있는 같은 모양으로 바꿈. 이름 사전과 mas/evs/men 스토리의 번역값만, 파일 형식 그대로 |
| `rules.json` + `tools/rules.py` | 원문 조건부 표기 통일. 일본어 키에 해당 단어가 있을 때만 번역문의 소수 표기를 원작자 다수 표기로 바꿈(받침이 바뀌면 조사도 보정). 스토리는 대상 아님 |
| `tools/sim_templates.py` | 모드의 화면 번역 방식(정확 일치 → 첫 글자 묶음의 틀, 파일 순서상 첫 일치)을 그대로 흉내 내 결과를 미리 확인. `--regress`로 틀 선택 변화 검사 |

## 틀(template) 순서

AbyssMod는 `{0}`·`{[name]}`이 든 outgame 키를 틀로 쓰고, 첫 글자 묶음 안에서 **파일 순서대로 처음 맞는 틀**을 씁니다.
그래서 `apply_overlay.py`는 마지막에 틀 키를 고정 글자가 많은 순으로 정렬합니다(같으면 원래 순서).
manifest 해시는 키 순서와 무관합니다. 2026-11-08 검사: 원작자 틀 예시 409건이 더 구체적인 틀로 바뀌었고 덜 구체적으로 바뀐 것은 0건,
화면에 일본어가 섞이던 예시 167건 → 0건.

## 원작자 업데이트와의 호환 규칙

1. 동기화하면 `translations/`는 원작자 최신본으로 통째로 교체되고, 이 폴더만 유지됩니다.
2. `additions`·`novels`는 원작자 값을 덮어씁니다(사용자 지정 우선순위). 단어·고유명사 표기는 원작자 쪽에 맞춥니다.
3. `overrides`는 원작자 값이 `from`과 달라져도 이 보강 값을 적용하고 "upstream changed, ours kept"로 보고합니다.
4. 성적인 장면·문장은 이 보강에서 쓰거나 고치지 않습니다. `user_r18/`은 사용자가 준 번역을 그대로 얹는 자리입니다.

## 자동 동기화 (`.github/workflows/sync-upstream.yml`)

매시 17분에 GitHub Actions가 `sync-upstream.sh`를 돌립니다(Actions 탭에서 수동 실행도 가능).

1. 원작자에게 새 커밋이 없으면 아무것도 하지 않습니다.
2. 있으면 원작자 파일을 그대로 가져오고 → 이 보강을 다시 얹고 → 원작자 manifest 스크립트로 manifest를 만들고
   → `verify.sh --no-repro`를 통과할 때만 커밋·푸시합니다. 실패하면 푸시하지 않으므로 게임은 직전 정상본을 계속 씁니다.
3. 검사는 원작자 자체의 문제는 그대로 통과시키고(원작자 우선), 이 보강이 새로 만든 문제만 막습니다.
4. 용어 통일 규칙은 원작자가 그 표기를 여전히 다수로 쓸 때만 적용됩니다. 원작자가 표기를 바꾸면 규칙이 저절로 꺼지고
   로그에 `RULE OFF`로 남습니다.

## additions 형식

```json
{ "m_items": { "日本語原文": "한국어" } }      // outgame + static의 해당 표 전체 필드
{ "_outgame_only": { "日本語原文": "한국어" } } // 화면 수집 문장 등 outgame 전용
```
