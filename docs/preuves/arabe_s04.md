# Arabe — articles de la loi 90-11 (JO n° 17/1990, édition arabe)

_Généré par `python scripts/arabe_manquants.py` à partir de `data/articles/90-11.jsonl` et du texte OCR `data/text/ar/1990/A1990017.txt`._

## 1. Les deux chiffres

| Mesure | Articles | Part |
|---|---|---|
| Extraction **automatique** (OCR double passe + nettoyage, sans intervention manuelle) | 145 / 158 | 91.8 % |
| Saisie manuelle sourcée et relue (`data/articles/90-11_ar_manuel.jsonl`) | 13 | — |
| Total avec saisie manuelle | 158 / 158 | 100.0 % |
| Source illisible (le système répond qu'il ne trouve pas) | 0 | — |
| Reste à saisir | 0 | — |

Le total avec saisie manuelle n'est **pas** un résultat de l'OCR : les deux chiffres se rapportent séparément.

## 2. Les 13 articles manquants en arabe

| Article | Voisins présents | Pages PDF des voisins | Page JO estimée¹ | Statut de saisie | Fin du texte OCR avant l'article suivant² |
|---|---|---|---|---|---|
| 16 | 15 / 17 | 4 → 4 | 564 | saisie_manuelle | `عامل القاصر في الاشغال الخطيرة أو التى تنعدم فيها النظافة أو تضر صحته أو تمس بأخلاقياته. تحدد عن طريق التنظيم.` |
| 35 | 34 / 36 | 6 → 6 | 566 | saisie_manuelle | `ناطق الجنوبية, شوم 2 3 المادة 34 : يحدد القانون أيام الاعياد والعطل المدفوعة الأجر. والعطل' أيام راحة قانونية.` |
| 49 | 48 / 50 | 6 → 7 | 567 | saisie_manuelle | `ن أو التنظيم أو الاتفاقيات أو الاتفاقات الجماعية تملي قواعد أكثر نفعا للعمال من تلك التئ نص عليها عقد العمل. .` |
| 60 | 59 / 61 | 7 → 7 | 567 | saisie_manuelle | `ن المستوى المهنيين للاستفادة من تكييف وقت عمله أو من عطلة خاصة:؛ مع الاحتفاظ بمنصب عمله, بشرط موافقة المستخدم.` |
| 69 | 68 / 71 | 8 → 8 | 568 | saisie_manuelle | `ن الى أنشطة أخرى يمكن للهيئة المستخدمة تطويرهاء أو تحويلهم الى التعويض عن التسريح من أجل تقليص عدد المستخدمين.` |
| 70 | 68 / 71 | 8 → 8 | 568 | saisie_manuelle | `ن الى أنشطة أخرى يمكن للهيئة المستخدمة تطويرهاء أو تحويلهم الى التعويض عن التسريح من أجل تقليص عدد المستخدمين.` |
| 79 | 78 / 80 | 9 → 9 | 569 | saisie_manuelle | ` أيام. ويضمن له المستخدم اشهارا واسعا في أوساط العمال المعنيين. الباب الرايع أجرة العمل الفصل الأول أحكام عامة` |
| 85 | 84 / 86 | 9 → 10 | 570 | saisie_manuelle | `كل مستخدم ضمان المساواة في الاجور بين العمال لكل عمل مساوي القيمة بدون أني تمييز. <<<PAGE 10>>> 0ح 75:4 نما .2` |
| 88 | 87 / 89 | 10 → 10 | 570 | saisie_manuelle | `لمسجلة, - الظروف الاقتصادية العامة. الفصل الثالث الامتيازات والضمانات بانتظام. عند حلول أجل استحقاقه. والوقاية` |
| 90 | 89 / 91 | 10 → 10 | 570 | saisie_manuelle | ` كما لا يمكن حجزها أو اقتطاعها مهما كان الباب. الخامس ومراقد مشاركة العمال الفصل الاول واعاد: ' أجهزة المشاركة` |
| 92 | 91 / 94 | 10 → 10 | 570 | saisie_manuelle | `عشرين عاملا. المنتخبين طبقا للمواد 91 و92 و99 من هذا القانون. ااام 1 تيد | الفصل الثاني صلاحيات اجهزة المشاركة` |
| 93 | 91 / 94 | 10 → 10 | 570 | saisie_manuelle | `عشرين عاملا. المنتخبين طبقا للمواد 91 و92 و99 من هذا القانون. ااام 1 تيد | الفصل الثاني صلاحيات اجهزة المشاركة` |
| 100 | 99 / 101 | 11 → 11 | 571 | saisie_manuelle | `تجاوز العدد 1000 عامل. المسائل الاجتماعية وتصدر حكمها الاولي والنهائي في غضون ثلاثين (30) يوما من تلقي القضية.` |

¹ page du PDF + 560 : déduit de `docs/preuves/verification_pdf.md` (art. 9 et 18 : PDF p. 4 = JO p. 564). **À confirmer sur le PDF** avant de la noter dans `page_jo`.
² ce que l'OCR a produit juste avant le début de l'article suivant : il aide à retrouver l'endroit, il ne doit **pas** être recopié (texte abîmé).

## 3. Constat côté français

* Articles absents de l'extraction française : [146]. L'article 146 existe dans le texte OCR mais y est numéroté « Art. 148 » (le 6 est lu comme un 8) ; l'extraction garde un seul « 148 » et perd le 146. Même correction à faire avec preuve : lire la page du PDF français.
* Le dénominateur de 158 articles vient du plus grand numéro trouvé (loi 90-11 : articles 1 à 158).

## 4. Taux d'erreur de l'OCR (page transcrite à la main)

Voir `docs/preuves/ocr_erreur_ar.md`, produit par `python scripts/ocr_erreur.py` après la transcription manuelle de la page indiquée dans `eval/ocr_ar_page_verite.txt`.

## 5. Édition de référence

Voir `docs/edition_reference.md`.