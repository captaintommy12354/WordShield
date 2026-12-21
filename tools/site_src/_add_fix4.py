# -*- coding: utf-8 -*-
"""给 es/pt/de/fr 补上因「去掉微信」而失效的 6 条译文。

背景：模板里把 desktop WeChat 写成了「支持捕获的应用」，实际它在默认排除
名单里（EXCLUDED_CHAT）。改掉原文后这几条键变了，四语需要重译。

★ 正字法铁律：西/葡/德/法必须带重音字母（también / também / standardmäßig /
  décompressez）。ASCII 化的译文一眼就是机器写的，别犯。
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
P = os.path.join(HERE, '_i18n_site.json')

K_APPS = ("Not just ChatGPT / Claude / Gemini in the browser - WPS AI, "
          "VS Code Copilot, Cursor and native AI clients are covered too.")
K_HIST = ("ChatGPT only remembers conversations inside its own web app - and they are "
          "hard to find and easy to lose. WordShield saves each prompt to a local "
          "database on your own PC the moment you type it, covering ChatGPT, Claude, "
          "DeepSeek, WPS AI, VS Code Copilot, Cursor and more, searchable by keyword "
          "/ source app / date.")
K_CHAT_Q = "Will it capture my WeChat / chat conversations?"
K_CHAT_A = ("No. Chat apps (WeChat, QQ, DingTalk, Lark, Slack, Discord, Teams and 29 in "
            "total), office apps (Word, Excel and 20 in total) and privacy-sensitive apps "
            "(password managers, remote desktop, terminals - 25 in total) are excluded by "
            "default: 74 apps in all. Your private conversations are never captured. You "
            "can enable any app manually in Settings if you actually want to.")
K_SUPP = ("Windows 10 / 11 (64-bit). Portable - unzip and run, about 120 MB. Covers "
          "ChatGPT / Claude / Gemini / DeepSeek in the browser, plus WPS AI, VS Code "
          "Copilot, Cursor and native AI clients. Chat and office apps - WeChat, QQ, "
          "DingTalk, Slack, Discord, Teams, Word, Excel and 70+ more - are excluded by "
          "default, so private conversations are never captured. You can enable any of "
          "them manually.")
K_STEP3 = ("Keep typing in ChatGPT / Claude / Cursor as usual - WordShield saves it in "
           "the background and finds it when you search")

ES = {
 K_APPS: "No solo ChatGPT / Claude / Gemini en el navegador: también cubre WPS AI, "
         "VS Code Copilot, Cursor y clientes de IA nativos.",
 K_HIST: "ChatGPT solo recuerda las conversaciones dentro de su propia aplicación web, y "
         "cuesta encontrarlas y es fácil perderlas. WordShield guarda cada prompt en una "
         "base de datos local de tu propio PC en el momento en que lo escribes: ChatGPT, "
         "Claude, DeepSeek, WPS AI, VS Code Copilot, Cursor y más, con búsqueda por "
         "palabra clave / aplicación de origen / fecha.",
 K_CHAT_Q: "¿Captura mis conversaciones de WeChat o de chat?",
 K_CHAT_A: "No. Las apps de chat (WeChat, QQ, DingTalk, Lark, Slack, Discord, Teams y 29 "
           "en total), las de ofimática (Word, Excel y 20 en total) y las sensibles "
           "(gestores de contraseñas, escritorio remoto, terminales - 25 en total) están "
           "excluidas por defecto: 74 apps en conjunto. Tus conversaciones privadas nunca "
           "se capturan. Puedes activar cualquier app manualmente en Ajustes si realmente "
           "lo quieres.",
 K_SUPP: "Windows 10 / 11 (64 bits). Portátil: descomprime y ejecuta, unos 120 MB. Cubre "
         "ChatGPT / Claude / Gemini / DeepSeek en el navegador, más WPS AI, VS Code "
         "Copilot, Cursor y clientes de IA nativos. Las apps de chat y ofimática "
         "(WeChat, QQ, DingTalk, Slack, Discord, Teams, Word, Excel y más de 70) están "
         "excluidas por defecto, así que tus conversaciones privadas nunca se capturan. "
         "Puedes activar cualquiera manualmente.",
 K_STEP3: "Sigue escribiendo en ChatGPT / Claude / Cursor como siempre: WordShield lo "
          "guarda en segundo plano y lo encuentra cuando buscas",
}
PT = {
 K_APPS: "Não apenas ChatGPT / Claude / Gemini no navegador: também cobre WPS AI, "
         "VS Code Copilot, Cursor e clientes de IA nativos.",
 K_HIST: "O ChatGPT só lembra as conversas dentro do seu próprio app web, e elas são "
         "difíceis de achar e fáceis de perder. O WordShield salva cada prompt num banco "
         "de dados local do seu próprio PC no momento em que você digita: ChatGPT, "
         "Claude, DeepSeek, WPS AI, VS Code Copilot, Cursor e mais, com busca por "
         "palavra-chave / app de origem / data.",
 K_CHAT_Q: "Ele captura minhas conversas de WeChat ou de chat?",
 K_CHAT_A: "Não. Apps de chat (WeChat, QQ, DingTalk, Lark, Slack, Discord, Teams e 29 no "
           "total), apps de escritório (Word, Excel e 20 no total) e apps sensíveis "
           "(gerenciadores de senha, área de trabalho remota, terminais - 25 no total) "
           "ficam excluídos por padrão: 74 apps ao todo. Suas conversas privadas nunca "
           "são capturadas. Você pode ativar qualquer app manualmente nas Configurações, "
           "se realmente quiser.",
 K_SUPP: "Windows 10 / 11 (64 bits). Portátil: descompacte e execute, cerca de 120 MB. "
         "Cobre ChatGPT / Claude / Gemini / DeepSeek no navegador, além de WPS AI, VS "
         "Code Copilot, Cursor e clientes de IA nativos. Apps de chat e escritório "
         "(WeChat, QQ, DingTalk, Slack, Discord, Teams, Word, Excel e mais de 70) ficam "
         "excluídos por padrão, então suas conversas privadas nunca são capturadas. Você "
         "pode ativar qualquer um manualmente.",
 K_STEP3: "Continue digitando no ChatGPT / Claude / Cursor como sempre: o WordShield salva "
          "em segundo plano e encontra quando você busca",
}
DE = {
 K_APPS: "Nicht nur ChatGPT / Claude / Gemini im Browser - auch WPS AI, VS Code Copilot, "
         "Cursor und native KI-Clients werden erfasst.",
 K_HIST: "ChatGPT erinnert sich nur an Gespräche innerhalb der eigenen Web-App - sie sind "
         "schwer zu finden und leicht zu verlieren. WordShield speichert jeden Prompt in "
         "dem Moment, in dem du ihn tippst, in einer lokalen Datenbank auf deinem eigenen "
         "PC: ChatGPT, Claude, DeepSeek, WPS AI, VS Code Copilot, Cursor und mehr, "
         "durchsuchbar nach Stichwort / Quell-App / Datum.",
 K_CHAT_Q: "Zeichnet es meine WeChat- oder Chat-Gespräche auf?",
 K_CHAT_A: "Nein. Chat-Apps (WeChat, QQ, DingTalk, Lark, Slack, Discord, Teams und "
           "insgesamt 29), Büro-Apps (Word, Excel und insgesamt 20) sowie sensible Apps "
           "(Passwort-Manager, Remote-Desktop, Terminals - insgesamt 25) sind "
           "standardmäßig ausgeschlossen: 74 Apps insgesamt. Deine privaten Gespräche "
           "werden nie erfasst. Du kannst jede App in den Einstellungen manuell "
           "aktivieren, wenn du es möchtest.",
 K_SUPP: "Windows 10 / 11 (64-Bit). Portabel - entpacken und starten, ca. 120 MB. Deckt "
         "ChatGPT / Claude / Gemini / DeepSeek im Browser ab sowie WPS AI, VS Code "
         "Copilot, Cursor und native KI-Clients. Chat- und Büro-Apps (WeChat, QQ, "
         "DingTalk, Slack, Discord, Teams, Word, Excel und über 70 weitere) sind "
         "standardmäßig ausgeschlossen, damit private Gespräche nie erfasst werden. Du "
         "kannst jede davon manuell aktivieren.",
 K_STEP3: "Tippe weiter wie gewohnt in ChatGPT / Claude / Cursor - WordShield speichert im "
          "Hintergrund und findet es, wenn du suchst",
}
FR = {
 K_APPS: "Pas seulement ChatGPT / Claude / Gemini dans le navigateur : WPS AI, VS Code "
         "Copilot, Cursor et les clients IA natifs sont aussi couverts.",
 K_HIST: "ChatGPT ne se souvient que des conversations dans sa propre application web, et "
         "elles sont difficiles à retrouver et faciles à perdre. WordShield enregistre "
         "chaque prompt dans une base locale de votre propre PC au moment où vous le "
         "tapez : ChatGPT, Claude, DeepSeek, WPS AI, VS Code Copilot, Cursor et plus "
         "encore, avec une recherche par mot-clé / application source / date.",
 K_CHAT_Q: "Va-t-il capturer mes conversations WeChat ou de messagerie ?",
 K_CHAT_A: "Non. Les applis de messagerie (WeChat, QQ, DingTalk, Lark, Slack, Discord, "
           "Teams et 29 au total), les applis bureautiques (Word, Excel et 20 au total) "
           "et les applis sensibles (gestionnaires de mots de passe, bureau à distance, "
           "terminaux - 25 au total) sont exclues par défaut : 74 applis en tout. Vos "
           "conversations privées ne sont jamais capturées. Vous pouvez activer n'importe "
           "quelle appli manuellement dans les paramètres si vous le souhaitez.",
 K_SUPP: "Windows 10 / 11 (64 bits). Portable - décompressez et lancez, environ 120 Mo. "
         "Couvre ChatGPT / Claude / Gemini / DeepSeek dans le navigateur, ainsi que WPS "
         "AI, VS Code Copilot, Cursor et les clients IA natifs. Les applis de messagerie "
         "et bureautiques (WeChat, QQ, DingTalk, Slack, Discord, Teams, Word, Excel et "
         "plus de 70 autres) sont exclues par défaut : vos conversations privées ne sont "
         "donc jamais capturées. Vous pouvez en activer une manuellement.",
 K_STEP3: "Continuez à écrire dans ChatGPT / Claude / Cursor comme d'habitude : WordShield "
          "enregistre en arrière-plan et retrouve tout quand vous cherchez",
}


def main():
    d = json.load(open(P, encoding='utf-8'))
    for lang, add in (('es', ES), ('pt', PT), ('de', DE), ('fr', FR)):
        t = d['strings'][lang]
        n = 0
        for k, v in add.items():
            if k not in t:
                t[k] = v
                n += 1
        print(f'{lang}: 补 {n} 条')
    json.dump(d, open(P, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    print('已写回')


if __name__ == '__main__':
    main()
