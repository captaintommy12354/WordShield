#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
给「杀毒软件误报说明」区块补 6 语种译文（es/pt/de/fr/ja/ko）。

铁律：键必须逐字等于模板里 data-en 的原文，写错一个字符就静默回退英文。
所以这里**从模板里现读** data-en，绝不手抄。

中文不走这里：中文页直接取模板的 data-zh 属性（人工写，质量最高）。
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TPL = os.path.join(ROOT, "tools", "site_src", "_template.html")
JSN = os.path.join(ROOT, "tools", "site_src", "_i18n_site.json")

# 从模板提取本区块的 data-en 原文（按出现顺序对应下面 5 组译文）
src = open(TPL, encoding="utf-8").read()
block = re.search(r'<div class="av-note".*?</div>\s*</div>', src, re.S)
assert block, "找不到 av-note 区块"
keys = re.findall(r'data-en="([^"]+)"', block.group(0))
# HTML 实体还原（&amp; 等），与生成器保持一致
import html as _h

keys = [_h.unescape(k) for k in keys]
assert len(keys) == 5, f"期望 5 条待翻译文案，实际 {len(keys)}: {keys}"

SETS = {
    # 1 标题 / 2 正文 / 3 SHA 标签 / 4 核验命令标签 / 5 收尾
    "es": [
        "⚠️ Aviso de falso positivo del antivirus",
        "WordShield lee los controles de entrada de texto (la misma familia de comportamiento que las herramientas de métodos de entrada y de pulsaciones), y el instalador aún no está firmado con código, por lo que algunos antivirus (p. ej. 360) lo marcan heurísticamente como troyano/riesgo. Es un falso positivo: WordShield no realiza ninguna llamada de red: bloquéalo en tu firewall y todas las funciones seguirán funcionando. Nunca se transmite nada fuera de tu PC.",
        "Suma de comprobación SHA-256 (verifica tu descarga):",
        "Verificar con PowerShell:",
        "Si está bloqueado, añade WordShield a la lista de permitidos de tu antivirus. La solución definitiva es firmar el instalador con código, lo cual está en curso.",
    ],
    "pt": [
        "⚠️ Aviso de falso positivo do antivírus",
        "O WordShield lê os controlos de entrada de texto (a mesma família de comportamento das ferramentas de método de entrada e de teclas), e o instalador ainda não tem assinatura de código, pelo que alguns antivírus (p. ex. 360) sinalizam-no heuristicamente como trojan/risco. É um falso positivo: o WordShield não faz chamadas de rede — bloqueie-o na firewall e todas as funções continuam a funcionar. Nada é transmitido para fora do seu PC.",
        "Soma de verificação SHA-256 (verifique o seu download):",
        "Verificar com o PowerShell:",
        "Se estiver bloqueado, adicione o WordShield à lista de permissões do antivírus. A solução definitiva é assinar o instalador com código, o que está em curso.",
    ],
    "de": [
        "⚠️ Hinweis zu Antivirus-Falschmeldungen",
        "WordShield liest Texteingabefelder (gleiche Verhaltensfamilie wie Eingabemethoden- und Tastaturtools), und das Installationspaket ist noch nicht codesigniert. Daher stufen einige Antivirenprogramme (z. B. 360) es heuristisch als Trojaner/Risiko ein. Das ist ein Fehlalarm: WordShield führt keine Netzwerkaufrufe aus — blockiere es in deiner Firewall und alle Funktionen arbeiten weiterhin. Es werden niemals Daten von deinem PC übertragen.",
        "SHA-256-Prüfsumme (bitte überprüfe deinen Download):",
        "Überprüfen mit PowerShell:",
        "Falls blockiert: füge WordShield zur Ausnahmeliste deines Antivirenprogramms hinzu. Die dauerhafte Lösung ist die Codesignierung des Installers, die gerade vorbereitet wird.",
    ],
    "fr": [
        "⚠️ Avertissement faux positif antivirus",
        "WordShield lit les contrôles de saisie de texte (même famille de comportement que les outils de méthode de saisie et de frappe), et le programme d'installation n'est pas encore signé numériquement : certains antivirus (par ex. 360) le signalent donc heuristiquement comme un cheval de Troie/risque. C'est un faux positif : WordShield n'effectue aucun appel réseau — bloquez-le dans votre pare-feu et toutes les fonctions continuent de marcher. Rien n'est jamais transmis hors de votre PC.",
        "Somme de contrôle SHA-256 (vérifiez votre téléchargement) :",
        "Vérifier avec PowerShell :",
        "S'il est bloqué, ajoutez WordShield à la liste blanche de votre antivirus. La solution définitive est la signature de code de l'installateur, qui est en cours.",
    ],
    "ja": [
        "⚠️ ウイルス対策ソフトの誤検知について",
        "WordShield はテキスト入力欄を読み取ります（入力メソッドやキー入力ツールと同系統の挙動です）。またインストーラはまだコード署名されていないため、一部のウイルス対策ソフト（例：360）がヒューリスティックに「トロイの木馬／リスク」と判定することがあります。これは誤検知です。WordShield はネットワーク通信を一切行いません。ファイアウォールで遮断してもすべての機能はそのまま動作し、お使いの PC から外部へ送信されるものは何もありません。",
        "SHA-256 チェックサム（ダウンロードしたファイルの検証用）：",
        "PowerShell で検証するには：",
        "ブロックされた場合は、WordShield をウイルス対策ソフトの許可リストに追加してください。根本的な解決策はインストーラへのコード署名であり、現在対応中です。",
    ],
    "ko": [
        "⚠️ 백신 오탐 안내",
        "WordShield는 텍스트 입력 컨트롤을 읽습니다(입력기 및 키 입력 도구와 동일한 계열의 동작입니다). 또한 설치 프로그램에 아직 코드 서명이 되어 있지 않아 일부 백신(예: 360)이 경험적 규칙으로 이를 트로이목마/위험으로 표시합니다. 이는 오탐입니다. WordShield는 네트워크 호출을 전혀 하지 않습니다. 방화벽에서 차단해도 모든 기능이 정상적으로 작동하며, 사용자의 PC 밖으로 전송되는 것은 아무것도 없습니다.",
        "SHA-256 체크섬(다운로드한 파일을 확인하세요):",
        "PowerShell로 확인하기:",
        "차단된 경우 WordShield를 백신 허용 목록에 추가하세요. 근본적인 해결책은 설치 프로그램에 코드 서명을 하는 것이며, 현재 진행 중입니다.",
    ],
}

data = json.load(open(JSN, encoding="utf-8"))
strings = data["strings"]
for lang, vals in SETS.items():
    assert len(vals) == len(keys)
    strings.setdefault(lang, {})
    for k, v in zip(keys, vals):
        strings[lang][k] = v
    print(f"  {lang}: 写入 {len(vals)} 条")

with open(JSN, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)
print("已写回 _i18n_site.json")
