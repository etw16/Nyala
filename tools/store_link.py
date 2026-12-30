# Trägt die Adresse im Play Store ein, nur in die fertigen Dateien der Store-Fassung.  python3 tools/store_link.py ORDNER
# In der Quelle und in „Nyala Test“ bleibt STORE leer. Ohne Adresse ist „App-Link teilen“ gesperrt und die Store-Zeile fehlt.
import sys,os
SPENDE="spende:'https://www.paypal.com/donate?business=nyala%40mail.de&item_name=Nyala&amount=5.00&currency_code=EUR&no_recurring=1'"
LINK='https://play.google.com/store/apps/details?id=de.nyala.app'
for l in ('de','en','fr','es','it'):
    p=os.path.join(sys.argv[1],f'app-{l}.js'); s=open(p,encoding='utf8').read()
    if s.count("const STORE='';")!=1: sys.exit(f'{p}: Stelle für die Store-Adresse nicht genau einmal gefunden')
    # Bis Google zustimmt, hat die Store-Fassung keinen Zahlungslink. Mit leerer Adresse fehlen „Nyala unterstützen“, der Hinweis und der PayPal-Absatz
    if s.count(SPENDE)!=1: sys.exit(f'{p}: Stelle für den Zahlungslink nicht genau einmal gefunden')
    open(p,'w',encoding='utf8').write(s.replace("const STORE='';",f"const STORE='{LINK}';").replace(SPENDE,"spende:''"))
print('Store-Adresse in fünf Sprachen eingetragen, Zahlungslink entfernt')
