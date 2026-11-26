"""Server-side translations (English and Kinyarwanda only).

English text is the key. tr("rw", "text {x}", x=1) returns the Kinyarwanda template if there is one, otherwise the
English text, so a missing translation can never break a page. DRAFT: all Kinyarwanda here needs review by a native
speaker before farmers rely on it.
"""
from __future__ import annotations

LANGS = ("en", "rw")


def norm(lang) -> str:
    return lang if lang in LANGS else "en"


RW = {
    # ---- advice engine
    "This is decision support, not a prescription. Use only products registered in your country, follow the label, and confirm serious or spreading problems with a local agricultural extension officer.":
        "Ibi ni inama zifasha gufata icyemezo, ntabwo ari urupapuro rw'umuganga. Koresha gusa imiti yemewe mu gihugu cyawe, ukurikize ibiri ku gapaki, kandi ibibazo bikomeye cyangwa byiyongera ubigishe inama umukozi ushinzwe ubuhinzi wo mu gace kawe.",
    "Check the plants again in 5 to 7 days. If new spots appear on healthy leaves, repeat the treatment and call an expert.":
        "Ongera ugenzure ibimera nyuma y'iminsi 5 kugeza kuri 7. Niba ibibara bishya bigaragaye ku mababi meza, subiramo kuvura kandi ubaze impuguke.",
    "Scout again in 3 to 4 days, looking under leaves and at growing tips. Compare numbers with today.":
        "Ongera ugenzure nyuma y'iminsi 3 kugeza kuri 4, urebe munsi y'amababi no ku mitwe y'amashami. Gereranya umubare n'uw'uyu munsi.",
    "Check the neighbouring plants every week. Remove any new infected plants immediately.":
        "Genzura ibimera bituranye buri cyumweru. Kuraho ako kanya igihingwa cyose gishya cyanduye.",
    "Keep scouting weekly.": "Komeza kugenzura buri cyumweru.",
    "No risk found": "Nta cyago cyabonetse", "Low risk": "Ibyago bike", "Moderate risk": "Ibyago biringaniye", "High risk": "Ibyago byinshi",
    "No known problem could be matched to this photo.": "Nta kibazo kizwi cyahuye n'iyi foto.",
    "Cannot assess": "Ntibishoboka kubipima",
    "Take a close, well-lit photo of one affected leaf on a plain background":
        "Fata ifoto yegereye kandi ifite urumuri ruhagije y'ibabi rimwe ryarwaye riri ku kintu cyoroshye (nta bindi bigaragara)",
    "Include a second photo of the underside of the leaf and one of the whole plant":
        "Ongeraho ifoto ya kabiri y'umugongo w'ibabi n'iy'igihingwa cyose",
    "If the plant is wilting or dying quickly, show it to a local extension officer":
        "Niba igihingwa gihunguka cyangwa gipfa vuba, kirebe umukozi ushinzwe ubuhinzi wo mu gace kawe",
    "Retake the photo and try again. Do not treat the plant based on this result.":
        "Ongera ufate ifoto ugerageze bundi bushya. Ntugakize igihingwa ushingiye kuri iri suzuma.",
    "The leaf shows spots, wilting, insects or webbing that you cannot identify.":
        "Ibabi rifite ibibara, rirahunguka, rifite udukoko cyangwa imyenda utashobora kumenya.",
    "The result is uncertain, so confirm it before you spray anything. The actions below are low-risk steps that are safe whichever problem it turns out to be.":
        "Igisubizo ntikizwi neza, bityo mbere yo gutera umuti uwo ari wo wose banza ukwemeze. Intambwe ziri hepfo nta byago zifite kandi zifasha uko ikibazo cyaba kiri kose.",
    "Current weather favours this problem ({t}°C, {h}% humidity). {note} Scout more often over the next few days.":
        "Ikirere cy'ubu gikunda iki kibazo ({t}°C, ubuhehere {h}%). {note} Genzura kenshi mu minsi iri imbere.",
    "Current weather ({t}°C, {h}% humidity) is less favourable for this problem, but conditions can change quickly.":
        "Ikirere cy'ubu ({t}°C, ubuhehere {h}%) ntigikunda cyane iki kibazo, ariko ibihe bishobora guhinduka vuba.",
    "Current weather favours this problem.": "Ikirere cy'ubu gikunda iki kibazo.",
    "The diagnosis is uncertain, so the real risk may differ.": "Isuzuma ntirizwi neza, bityo ibyago nyabyo bishobora gutandukana.",
    "This problem is found on many crops, including {name}.": "Iki kibazo kiboneka ku bihingwa byinshi, harimo {name}.",
    "{disease} is commonly reported on {name}, which fits this result.": "{disease} ikunze kuvugwa kuri {name}, bihuye n'iri suzuma.",
    "{disease} is mostly reported on crops such as {shown}. It is less common on {name}, so double-check the symptoms before treating.":
        "{disease} ikunze kuvugwa ku bihingwa nka {shown}. Ntibisanzwe kuri {name}, bityo subiramo ibimenyetso mbere yo kuvura.",
    "Your nitrogen level is high for this crop. Too much nitrogen gives soft growth that this problem likes, so hold back on nitrogen fertiliser.":
        "Azote iri hejuru kuri iki gihingwa. Azote nyinshi itera gukura koroshye iki kibazo gikunda, bityo irinde gushyiramo ifumbire y'azote.",
    "{low} is below the usual range for this crop. Balanced nutrition helps the plant recover, so see the soil advice in the Crop advisor.":
        "{low} iri munsi y'urugero rusanzwe kuri iki gihingwa. Intungamubiri zingana zifasha igihingwa gukira, bityo reba inama z'ubutaka mu Mujyanama w'ibihingwa.",
    # ---- disease service
    "The model is not able to match this image to any problem it knows. It may show a different crop or problem, or the photo may be unclear.":
        "Isuzuma ntiribasha guhuza iyi foto n'ikibazo na kimwe rizi. Ishobora kuba yerekana igihingwa cyangwa ikibazo gitandukanye, cyangwa ifoto itaboneka neza.",
    "The model sees more than one possible cause. Treat the result as a lead, and retake the photo or ask an expert to confirm.":
        "Isuzuma ribona ibishobora kuba intandaro birenze kimwe. Fata iri suzuma nk'ikimenyetso gusa, kandi wongere ufate ifoto cyangwa ubaze impuguke kugira ngo yemeze.",
    "The model did not detect a supported disease or pest. This does not confirm that the plant is healthy. If symptoms are visible, retake a close, well-lit photo or ask an extension officer.":
        "Iyi model ntiyabonye indwara cyangwa udukoko iri ishyigikiye. Ibi ntibihamya ko igihingwa kizima. Niba ubonye ibimenyetso, ongera ufate ifoto yegereye kandi ifite urumuri rwiza, cyangwa ubaze umukozi ushinzwe ubuhinzi.",
    "The model is clearly leaning towards this result.": "Isuzuma ryerekana neza iki gisubizo.",
    "The photo is very dark. Retake it in daylight.": "Ifoto ifite umwijima mwinshi. Yifate bundi bushya ku manywa.",
    "The photo is overexposed. Avoid direct glare on the leaf.": "Ifoto ifite urumuri rwinshi cyane. Irinde izuba ryinshi rikubita ku ibabi.",
    "The photo looks blurry. Hold the phone steady and focus on the affected leaf.":
        "Ifoto isa n'itagaragara neza. Fata telefoni ihagaze kandi wibande ku ibabi ryarwaye.",
    "Little plant material is visible. Fill the frame with the leaf.": "Igihingwa kigaragara gicye. Uzuza ifoto n'ibabi.",
    # ---- crop service
    "Nitrogen": "Azote", "Phosphorus": "Fosifore", "Potassium": "Potasiyumu", "Temperature": "Ubushyuhe",
    "Humidity": "Ubuhehere", "Soil pH": "pH y'ubutaka", "Rainfall": "Imvura",
    "Add a nitrogen source such as well-rotted manure, compost or a nitrogen fertiliser. Split the dose across the season.":
        "Ongeramo isoko y'azote nk'ifumbire y'imborera yaboze neza, kompositi cyangwa ifumbire mvaruganda y'azote. Gabanya ingano mu bihe bitandukanye by'ihinga.",
    "Add a phosphorus source such as compost, bone meal or a phosphate fertiliser. Mix it into the root zone at planting.":
        "Ongeramo isoko ya fosifore nka kompositi, ifu y'amagufwa cyangwa ifumbire ya fosifati. Yivange mu mizi igihe utera.",
    "Add a potassium source such as wood ash (in moderation), compost or a potash fertiliser.":
        "Ongeramo isoko ya potasiyumu nk'ivu ry'inkwi (mu rugero), kompositi cyangwa ifumbire ya potashi.",
    "The soil is more acidic than this crop likes. Agricultural lime raises pH. Apply based on a soil test.":
        "Ubutaka bufite aside nyinshi kurusha uko iki gihingwa gikunda. Ishwagara y'ubuhinzi izamura pH. Ikoreshwe hashingiwe ku isuzuma ry'ubutaka.",
    "Nitrogen is above the usual range. Skip nitrogen fertiliser for now, since too much gives soft growth that pests and disease prefer.":
        "Azote iri hejuru y'urugero rusanzwe. Reka gushyiramo ifumbire y'azote ubu, kuko nyinshi itera gukura koroshye udukoko n'indwara bikunda.",
    "Phosphorus is above the usual range. Skip phosphate fertiliser this season.":
        "Fosifore iri hejuru y'urugero rusanzwe. Reka gushyiramo ifumbire ya fosifati muri iki gihembwe.",
    "Potassium is above the usual range. Skip potash fertiliser this season.":
        "Potasiyumu iri hejuru y'urugero rusanzwe. Reka gushyiramo ifumbire ya potashi muri iki gihembwe.",
    "The soil is more alkaline than this crop likes. Compost and elemental sulfur can lower pH slowly. Apply based on a soil test.":
        "Ubutaka bufite alikali nyinshi kurusha uko iki gihingwa gikunda. Kompositi na sulfure bishobora kugabanya pH buhoro buhoro. Bikoreshwe hashingiwe ku isuzuma ry'ubutaka.",
    "It is cooler than this crop prefers. Consider planting in a warmer season or using protected cultivation.":
        "Harakonje kurusha uko iki gihingwa gikunda. Tekereza guhinga mu gihembwe gishyushye cyangwa gukoresha uburyo bwo kugikingira.",
    "It is warmer than this crop prefers. Consider mulching, shade or planting in a cooler season.":
        "Hashyushye kurusha uko iki gihingwa gikunda. Tekereza gutwikira ubutaka (mulching), igicucu cyangwa guhinga mu gihembwe gikonje.",
    "Humidity is lower than this crop prefers. Mulch to keep soil moisture.":
        "Ubuhehere buri hasi kurusha uko iki gihingwa gikunda. Twikira ubutaka kugira ngo bugumane ubuhehere.",
    "Humidity is higher than this crop prefers. Watch for fungal disease and keep good airflow.":
        "Ubuhehere buri hejuru kurusha uko iki gihingwa gikunda. Rinda indwara z'ibihumyo kandi ugumishe umwuka uhagije.",
    "Rainfall is lower than this crop prefers. Plan irrigation.":
        "Imvura iri hasi kurusha uko iki gihingwa gikunda. Teganya kuhira.",
    "Rainfall is higher than this crop prefers. Make sure fields drain well.":
        "Imvura iri hejuru kurusha uko iki gihingwa gikunda. Menya neza ko umurima unyuzamo amazi neza.",
    "The model is very sure about this match.": "Isuzuma rirabyizeye cyane.",
    "{a} and {b} are close. Compare local market prices, water and labour before deciding.":
        "{a} na {b} biregeranye. Gereranya ibiciro by'isoko ryo mu gace kawe, amazi n'abakozi mbere yo gufata icyemezo.",
    "The model has a preferred crop but also sees other options. Check the alternatives.":
        "Isuzuma rifite igihingwa ryahisemo ariko rinabona ubundi buryo. Reba ibindi bihingwa.",
    # ---- dashboard tips
    "Start by registering your farm. Everything else in the portal hangs off it.":
        "Tangira wandikisha umurima wawe. Ibindi byose biri ku rubuga bishingiye kuri wo.",
    "Add the crops you are growing so the portal can track growth and remind you of harvest dates.":
        "Ongeramo ibihingwa uhinga kugira ngo urubuga rukurikirane imikurire kandi rukwibutse amatariki y'isarura.",
    "{n} farm task is overdue. Finish or reschedule it.": "Umurimo {n} wo ku murima warenze igihe. Uwurangize cyangwa uwuvugurure.",
    "{n} farm tasks are overdue. Finish or reschedule them.": "Imirimo {n} yo ku murima yarenze igihe. Yirangize cyangwa uyivugurure.",
    "{crop} on {farm} is due for harvest around {date}.": "{crop} kuri {farm} giteganyijwe gusarurwa mu gihe cya {date}.",
    "No growth record for {crop} on {farm} in the last 2 weeks. A quick note helps you spot problems early.":
        "Nta nyandiko y'imikurire ya {crop} kuri {farm} mu byumweru 2 bishize. Inyandiko ngufi igufasha kubona ibibazo hakiri kare.",
    "{disease} on {crop} was found recently. Check the plants again 5 to 7 days after treatment.":
        "{disease} kuri {crop} yabonetse vuba aha. Ongera ugenzure ibimera nyuma y'iminsi 5 kugeza kuri 7 umaze kuvura.",
    "{disease} was found recently. Check the plants again 5 to 7 days after treatment.":
        "{disease} yabonetse vuba aha. Ongera ugenzure ibimera nyuma y'iminsi 5 kugeza kuri 7 umaze kuvura.",
    # ---- notifications, email, SMS
    "Overdue: {title}": "Byarenze igihe: {title}", "Coming up: {title}": "Biri hafi: {title}",
    "{farm}. Due {date}.": "{farm}. Itariki ntarengwa: {date}.",
    "Harvest time for {crop}": "Igihe cyo gusarura {crop}", "{farm}. Expected {date}.": "{farm}. Biteganyijwe ku wa {date}.",
    "Farm reminders: {n}": "Ibyibutsa byo ku murima: {n}",
    "Hello {name},\n\nHere is what needs your attention on your farm:\n\n{items}\n\nOpen the Farmer Portal: {url}\n\nYou can turn these reminders off in My profile.\n":
        "Muraho {name},\n\nDore ibikeneye kwitabwaho ku murima wawe:\n\n{items}\n\nFungura urubuga rw'umuhinzi: {url}\n\nUshobora kuzimya ibi byibutsa muri \"Umwirondoro wanjye\".\n",
    "Farmer Portal: {summary} {url}": "Urubuga rw'umuhinzi: {summary} {url}",
    "{n} overdue": "{n} byarenze igihe", "{n} due soon": "{n} biri hafi", "{n} harvest": "{n} isarura",
    # ---- misc messages
    "Choose a crop from your own list.": "Hitamo igihingwa mu rutonde rwawe.",
}


def tr(lang: str, text: str, **kw) -> str:
    out = RW.get(text, text) if lang == "rw" else text
    return out.format(**kw) if kw else out
