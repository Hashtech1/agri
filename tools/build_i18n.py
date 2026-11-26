"""Builds static/farmer/i18n.js (the Kinyarwanda dictionary for the farmer portal).
DRAFT translations: they must be reviewed by a Kinyarwanda speaker before farmers rely on them."""
import json
from pathlib import Path

RW = {
# ---- account and sign-in
"Farmer Portal": "Urubuga rw'Umuhinzi", "Account": "Konti", "Sign in": "Injira", "Create account": "Fungura konti", "Sign out": "Sohoka",
"Welcome back": "Murakaza neza", "Sign in to see your farms, tasks and plant checks.": "Injira kugira ngo urebe imirima yawe, imirimo n'isuzuma ry'ibihingwa.",
"Email": "Imeri", "Password": "Ijambobanga", "Show": "Erekana", "Hide": "Hisha", "Keep me signed in on this device": "Mpore nkinjiye kuri iki gikoresho",
"Forgot your password?": "Wibagiwe ijambobanga?", "New here? Create an account": "Uri mushya? Fungura konti", "Create your farmer account": "Fungura konti y'umuhinzi",
"Free. It takes a minute, and your records stay private to you.": "Ni ubuntu. Bifata umunota umwe, kandi amakuru yawe aguma ari ayawe wenyine.",
"Full name": "Amazina yombi", "Phone": "Telefoni", "District or area": "Akarere cyangwa agace", "e.g. Musanze": "urugero: Musanze", "Repeat password": "Subiramo ijambobanga",
"At least {n} characters. A short sentence works well.": "Nibura inyuguti {n}. Interuro ngufi irahagije.", "At least {n} characters.": "Nibura inyuguti {n}.",
"I already have an account": "Mfite konti", "Reset your password": "Ongera ushyireho ijambobanga",
"Enter your email and we will send you a link to choose a new password.": "Andika imeri yawe tukohereze umurongo wo guhitamo ijambobanga rishya.",
"Send reset link": "Ohereza umurongo wo kuryongera", "Back to sign in": "Subira ku kwinjira", "Demo mode:": "Uburyo bwo kugerageza:", "open the reset link": "fungura umurongo wo kuryongera",
"Choose a new password": "Hitamo ijambobanga rishya", "Pick a password you have not used on this account before.": "Hitamo ijambobanga utarigeze ukoresha kuri iyi konti.",
"New password": "Ijambobanga rishya", "Repeat new password": "Subiramo ijambobanga rishya", "Save new password": "Bika ijambobanga rishya",
"This link has expired": "Uyu murongo warangije igihe", "Reset links work once and for a short time. Ask for a new one.": "Imirongo yo kongera ijambobanga ikora inshuro imwe kandi mu gihe gito. Saba undi mushya.",
"Send a new link": "Ohereza umurongo mushya", "Password changed. Sign in with your new password.": "Ijambobanga ryahindutse. Injira ukoresheje irishya.",
"Know your fields. Catch problems early.": "Menya imirima yawe. Fata ibibazo hakiri kare.",
"Keep your farms, crops and tasks in one place, and check a sick leaf with your phone camera.": "Bika imirima, ibihingwa n'imirimo yawe ahantu hamwe, kandi usuzume ibabi ryarwaye ukoresheje telefoni yawe.",
"Photo check for 10 common crop problems": "Gusuzuma ukoresheje ifoto ibibazo 10 bikunze kugaragara ku bihingwa", "Reminders for tasks and harvest dates": "Ibyibutsa by'imirimo n'amatariki y'isarura",
"Your records are private to your account": "Amakuru yawe ni ibanga rya konti yawe", "Language": "Ururimi", "Please wait…": "Tegereza…",
# ---- navigation
"Home": "Ahabanza", "My farms": "Imirima yanjye", "My crops": "Ibihingwa byanjye", "Tasks": "Imirimo", "Growth notes": "Inyandiko z'imikurire", "Harvests": "Isarura",
"Diagnose a plant": "Suzuma igihingwa", "Past diagnoses": "Isuzuma ryashize", "Crop advisor": "Umujyanama w'ibihingwa", "Farming tips": "Inama z'ubuhinzi", "Reports": "Raporo",
"Farm": "Umurima", "Plant health": "Ubuzima bw'ibihingwa", "Records": "Inyandiko", "More": "Ibindi", "Diagnose": "Suzuma", "Farms": "Imirima", "Crops": "Ibihingwa",
"Notifications": "Amatangazo", "My profile": "Umwirondoro wanjye",
# ---- dashboard
"Good morning": "Mwaramutse", "Good afternoon": "Mwiriwe", "Good evening": "Mwiriwe", "Check a plant": "Suzuma igihingwa", "Add a task": "Ongeraho umurimo",
"farm": "umurima", "farms": "imirima", "crops growing": "ibihingwa bikura", "open tasks": "imirimo itarakorwa", "{n} overdue": "{n} yarenze igihe",
"kg harvested this year": "kg zasaruwe uyu mwaka", "Set up your farm in three steps": "Tegura umurima wawe mu ntambwe eshatu", "Register your farm": "Andikisha umurima wawe",
"Name, place and size. You can add more farms later.": "Izina, aho uri n'ingano. Ushobora kongeraho indi mirima nyuma.", "Add the crops you grow": "Ongeraho ibihingwa uhinga",
"Planting date and expected harvest, so we can remind you.": "Itariki yo gutera n'isarura riteganyijwe, kugira ngo tukwibutse.", "Check plants and plan tasks": "Suzuma ibihingwa kandi uteganye imirimo",
"Photograph a sick leaf for advice, and schedule work.": "Fata ifoto y'ibabi ryarwaye ubone inama, kandi uteganye imirimo.", "Register my farm": "Andikisha umurima wanjye",
"Advice for you": "Inama zikugenewe", "Needs your attention": "Bikeneye ko ubyitaho", "Nothing urgent. Nice work.": "Nta kintu cyihutirwa. Mwakoze neza.", "Coming up": "Biri hafi",
"No tasks due this week.": "Nta mirimo iteganyijwe muri iki cyumweru.", "All tasks": "Imirimo yose", "Harvest soon": "Isarura riri hafi", "No harvests expected in the next 30 days.": "Nta sarura riteganyijwe mu minsi 30 iri imbere.",
"Recent plant checks": "Isuzuma ry'ibihingwa rya vuba", "You have not checked a plant yet.": "Ntabwo urasuzuma igihingwa.", "View": "Reba", "Mark done: {title}": "Emeza ko byarangiye: {title}",
"Task done. Well done!": "Umurimo urarangiye. Mwakoze!", "Overdue": "Byarenze igihe", "today": "uyu munsi", "tomorrow": "ejo", "yesterday": "ejo hashize", "in {n} days": "nyuma y'iminsi {n}", "{n} days ago": "hashize iminsi {n}",
# ---- farms
"Every crop, task and harvest belongs to a farm.": "Buri gihingwa, umurimo n'isarura bifitanye isano n'umurima.", "Add a farm": "Ongeraho umurima", "No farms yet": "Nta murima urabaho",
"Register your first farm to start adding crops and tasks.": "Andikisha umurima wawe wa mbere utangire kongeramo ibihingwa n'imirimo.", "{n} crop": "igihingwa {n}", "{n} crops": "ibihingwa {n}",
"Location not set": "Aho umurima uherereye ntihagaragajwe", "Size not set": "Ingano ntiragaragazwa", "{soil} soil": "Ubutaka: {soil}", "Edit": "Hindura", "Delete": "Siba",
"Delete {name}? Its crops, tasks, growth notes and harvest records will be deleted too.": "Gusiba {name}? Ibihingwa, imirimo, inyandiko z'imikurire n'iz'isarura byayo na byo bizasibwa.",
"Add farm": "Ongeraho umurima", "Edit farm": "Hindura umurima", "Farm name": "Izina ry'umurima", "e.g. Hillside plot": "urugero: Umurima w'umusozi", "District": "Akarere",
"Sector or village": "Umurenge cyangwa umudugudu", "Size (hectares)": "Ingano (hegitari)", "1 hectare = 10,000 square metres.": "Hegitari 1 = metero kare 10,000.", "Soil type": "Ubwoko bw'ubutaka",
"Water source": "Isoko y'amazi", "Notes": "Inyandiko", "optional": "si ngombwa", "None": "Nta na kimwe", "Save": "Bika", "Cancel": "Bireke", "Saved.": "Byabitswe.", "Changes saved.": "Impinduka zabitswe.",
"Deleted.": "Byasibwe.", "Are you sure?": "Urabyizeye?", "Clay": "Ibumba", "Loam": "Loam", "Sandy": "Umusenyi", "Silt": "Silt", "Peat": "Peat", "Other": "Ikindi",
"Rain-fed": "Imvura", "Irrigated": "Kuhira", "River or stream": "Uruzi cyangwa umugezi", "Borehole or well": "Iriba cyangwa umwobo w'amazi",
# ---- crops
"What you are growing, where, and when it should be ready.": "Ibyo uhinga, aho ubihinga, n'igihe bizaba byeze.", "Add a crop": "Ongeraho igihingwa", "Register a farm first": "Banza wandikishe umurima",
"Crops are planted on a farm, so add your farm before your crops.": "Ibihingwa bihingwa ku murima, bityo banza wongere umurima mbere y'ibihingwa.", "Filter": "Muyunguruzi", "All": "Byose",
"Growing": "Kirakura", "Planned": "Giteganyijwe", "Harvested": "Cyasaruwe", "Failed": "Cyapfuye", "All farms": "Imirima yose", "All crops": "Ibihingwa byose",
"Planted {date}": "Cyatewe ku wa {date}", "Harvest expected {date}": "Isarura riteganyijwe ku wa {date}", "{n} plant check": "isuzuma {n}", "{n} plant checks": "amasuzuma {n}",
"last: {name}, {when}": "iheruka: {name}, {when}", "Growth note": "Inyandiko y'imikurire", "Record harvest": "Andika isarura", "Check plant": "Suzuma igihingwa",
"Plant checks for {crop}": "Amasuzuma y'igihingwa {crop}", "Close": "Funga", "Delete {name}? Its growth notes and harvest records will be deleted too.": "Gusiba {name}? Inyandiko z'imikurire n'iz'isarura byacyo na byo bizasibwa.",
"No crops here": "Nta bihingwa hano", "Try a different filter.": "Gerageza ikindi muyunguruzi.", "Add the crops you are growing.": "Ongeramo ibihingwa uhinga.", "Add crop": "Ongeraho igihingwa", "Edit crop": "Hindura igihingwa",
"Crop": "Igihingwa", "Start typing, e.g. Maize": "Tangira wandike, urugero: Ibigori", "Variety": "Ubwoko", "Area planted (hectares)": "Ubuso bwahinzwe (hegitari)", "Planting date": "Italiki yo gutera",
"Expected harvest date": "Italiki y'isarura iteganyijwe", "Status": "Imiterere",
# ---- tasks
"Plan the work and tick it off. We remind you when a task is close.": "Teganya imirimo kandi uyiremeze ikozwe. Tuzakwibutsa umurimo uri hafi.", "To do": "Itarakorwa", "Done": "Yarangiye",
"Nothing to do": "Nta cyo gukora", "Add a task such as watering, weeding or spraying.": "Ongeraho umurimo nko kuhira, kurandura ibyatsi cyangwa gutera umuti.", "No finished tasks yet": "Nta mirimo irarangira",
"Tasks you tick off appear here.": "Imirimo wemeje ko yarangiye igaragara hano.", "Tasks belong to a farm.": "Imirimo ifitanye isano n'umurima.", "Mark as not done: {title}": "Emeza ko bitarangiye: {title}",
"Delete this task?": "Gusiba uyu murimo?", "Add task": "Ongeraho umurimo", "Edit task": "Hindura umurimo", "Type of task": "Ubwoko bw'umurimo", "What needs doing": "Ibigomba gukorwa",
"e.g. Weed the maize rows": "urugero: Randura ibyatsi mu bigori", "Due date": "Italiki ntarengwa", "Watering": "Kuhira", "Fertilising": "Gushyiraho ifumbire", "Weeding": "Kurandura ibyatsi",
"Spraying": "Gutera umuti", "Pruning": "Gutema ibiti", "Planting": "Gutera", "Harvesting": "Gusarura",
# ---- growth and harvest
"Short notes on how each crop is doing. Patterns show up over weeks.": "Inyandiko ngufi z'uko buri gihingwa gihagaze. Ibigenda bigaragara mu byumweru.", "Add a note": "Ongeraho inyandiko",
"Add growth note": "Ongeraho inyandiko y'imikurire", "Edit growth note": "Hindura inyandiko y'imikurire", "Add a crop first": "Banza wongere igihingwa",
"Growth notes are written for a crop you have registered.": "Inyandiko z'imikurire zandikwa ku gihingwa wamaze kwandikisha.", "No growth notes yet": "Nta nyandiko z'imikurire ziraboneka",
"Note the stage, height and health of a crop now and then.": "Andika urwego, uburebure n'ubuzima bw'igihingwa rimwe na rimwe.", "Delete this growth note?": "Gusiba iyi nyandiko y'imikurire?",
"Date": "Itariki", "Growth stage": "Urwego rw'imikurire", "Germination": "Kumera", "Seedling": "Ingemwe", "Vegetative": "Gukura", "Flowering": "Kurabya", "Fruiting": "Kwera imbuto", "Maturity": "Kwera",
"Plant height (cm)": "Uburebure bw'igihingwa (cm)", "How do the plants look?": "Ibihingwa bimeze bite?", "Good": "Byiza", "Fair": "Biringaniye", "Poor": "Bibi", "Average": "Biringaniye",
"What you picked, how much, and what it earned.": "Ibyo wasaruye, ingano, n'ibyo byinjije.", "Record a harvest": "Andika isarura", "Add harvest": "Ongeraho isarura", "Edit harvest": "Hindura isarura",
"kg harvested in {year}": "kg zasaruwe mu {year}", "income in {year} (from prices you entered)": "amafaranga yinjiye mu {year} (hashingiwe ku biciro wanditse)", "{q} quality": "ubwiza: {q}", "{p} per kg": "{p} kuri kg",
"No harvests recorded": "Nta sarura ryanditswe", "When you harvest, record the quantity to track yield and income.": "Iyo usaruye, andika ingano kugira ngo ukurikirane umusaruro n'amafaranga yinjiye.",
"Delete this harvest record?": "Gusiba iyi nyandiko y'isarura?", "Harvests are recorded against a crop.": "Isarura ryandikwa ku gihingwa.", "Harvest date": "Italiki y'isarura", "Quantity (kg)": "Ingano (kg)",
"Quality": "Ubwiza", "Selling price per kg": "Igiciro cyo kugurisha kuri kg", "Mark this crop as harvested": "Emeza ko iki gihingwa cyasaruwe",
# ---- plant check
"Photograph one affected leaf in daylight. Fill the frame with the leaf and keep it in focus.": "Fata ifoto y'ibabi rimwe ryarwaye ku manywa. Uzuza ifoto n'ibabi kandi uryifate neza.",
"Take or choose a leaf photo": "Fata cyangwa uhitemo ifoto y'ibabi", "Choose a different photo": "Hitamo indi foto", "Which crop is it?": "Ni igihingwa kihe?",
"save the result to one of your crops": "bika igisubizo ku kimwe mu bihingwa byawe", "Not sure or not listed": "Simbizi cyangwa ntikiri ku rutonde", "Check this plant": "Suzuma iki gihingwa",
"Checking…": "Birasuzumwa…", "Choose or take a photo first.": "Banza uhitemo cyangwa ufate ifoto.", "This photo is larger than {mb} MB. Take it again at a lower quality.": "Iyi foto irengeje MB {mb}. Yifate bundi bushya mu bwiza buto.",
"Your chosen photo": "Ifoto wahisemo", "Your photo": "Ifoto yawe", "The photo you uploaded": "Ifoto washyizeho", "Areas the model focused on": "Ibice isuzuma ryibanzeho", "Where the model looked": "Aho isuzuma ryarebye",
"We could not recognise this": "Ntitwabashije kumenya iki kibazo", "Confident match": "Ihuye neza", "Not sure": "Ntibizwi neza", "Not recognised": "Ntibyamenyekanye", "Crop: {crop}": "Igihingwa: {crop}",
"Saved to {crop} on {farm}": "Byabitswe ku gihingwa {crop} kuri {farm}", "saved to {farm}": "byabitswe kuri {farm}", "Confidence {pct}%": "Icyizere {pct}%", "What to do now": "Icyo gukora ubu",
"Symptoms to look for": "Ibimenyetso ugomba kureba", "Natural and organic options": "Uburyo karemano", "Chemical options": "Uburyo bw'imiti", "How to stop it coming back": "Uko wakumira ko byongera kuza",
"Follow up": "Gukurikirana", "Talk to an extension officer if": "Baza umukozi ushinzwe ubuhinzi niba", "Other possibilities": "Ibindi bishoboka", "Remind me to re-check in a week": "Nibutse kongera gusuzuma nyuma y'icyumweru",
"Expert guidance": "Inama zitanzwe n'inzobere", "Supplemental information from agricultural experts. It does not change the image model result.": "Amakuru y'inyongera atanzwe n'inzobere mu buhinzi. Ntabwo ahindura igisubizo cy'isuzuma ry'ifoto.",
"Treatments are hidden because this result is uncertain.": "Imiti n'uburyo bwo kuvura byahishwe kuko igisubizo kitizewe.", "Diagnosis guide": "Ubuyobozi bwo gusuzuma",
"Reported symptoms": "Ibimenyetso byagaragaye", "Diagnostic signs": "Ibimenyetso byo gusuzuma", "Source": "Inkomoko",
"Precautions": "Ibyitonderwa", "Safety information": "Amakuru y'umutekano", "Growth stage": "Icyiciro cy'imikurire",
"Re-check {crop} for {disease}": "Ongera usuzume {crop} ushaka {disease}", "plants": "ibihingwa", "Pest": "Udukoko", "Fungal": "Ibihumyo", "Viral": "Virusi", "Healthy": "Bizima", "Unknown": "Ntibizwi",
"Anthracnose": "Anthracnose", "Aphids": "Aphids", "Fall Armyworm": "Fall Armyworm", "Healthy plant": "Igihingwa kizima", "Leaf Curl Virus": "Virusi yizingurura amababi", "Mites": "Mites", "Mosaic Virus": "Virusi ya mozayike",
"Powdery Mildew": "Ifu y'umweru ku mababi (Powdery Mildew)", "Shoot and Fruit Borer": "Udukoko dutobora amashami n'imbuto (Shoot and Fruit Borer)", "Thrips": "Thrips",
# ---- advisor
"Enter your soil test results and local weather to see which crop suits them best.": "Andika ibisubizo by'isuzuma ry'ubutaka n'iteganyagihe ryo mu gace kawe urebe igihingwa gihuye na byo neza.",
"Fill the weather from a town": "Uzuza iteganyagihe uhereye ku mujyi", "Fill": "Uzuza", "Uses the last few weeks of weather there.": "Rikoresha iteganyagihe ry'ibyumweru bike bishize aho hantu.",
"Type a town first.": "Banza wandike umujyi.", "Looking up the weather…": "Hashakishwa iteganyagihe…",
"Filled from recent weather near {place}. Check the numbers, and enter your own soil values.": "Byujujwe hashingiwe ku iteganyagihe rya vuba hafi ya {place}. Genzura imibare kandi wandike iy'ubutaka bwawe.",
"Nitrogen (kg/ha)": "Azote (kg/ha)", "Phosphorus (kg/ha)": "Fosifore (kg/ha)", "Potassium (kg/ha)": "Potasiyumu (kg/ha)", "Soil pH": "pH y'ubutaka", "Temperature (°C)": "Ubushyuhe (°C)",
"Humidity (%)": "Ubuhehere (%)", "Rainfall (mm per month)": "Imvura (mm ku kwezi)", "Recommend a crop": "Nsaba igihingwa gikwiye", "Best match for your conditions": "Igihingwa gihuye neza n'ibihe byawe",
"How your conditions compare": "Uko ibihe byawe bigereranywa", "Measure": "Igipimo", "Yours": "Ibyawe", "Ideal": "Ibikwiye", "Result": "Igisubizo", "to": "kugeza kuri", "In range": "Biri mu rugero",
"Too low": "Biri hasi cyane", "Too high": "Biri hejuru cyane", "Soil advice": "Inama ku butaka", "Climate notes": "Inyandiko ku kirere", "Other crops that could work": "Ibindi bihingwa bishobora kwera",
"Fit to your conditions {pct}%": "Bihuye n'ibihe byawe ku kigero cya {pct}%",
# ---- history, learn
"Every plant check and crop recommendation you have run.": "Isuzuma ry'ibihingwa n'inama ku bihingwa wakoresheje byose.", "Clear all": "Siba byose", "Plant check": "Isuzuma ry'igihingwa",
"Crop advice": "Inama ku gihingwa", "Back to the list": "Subira ku rutonde", "Nothing here yet": "Nta kintu kiraboneka", "Your plant checks and crop recommendations are saved here.": "Isuzuma ry'ibihingwa n'inama ku bihingwa byawe bibikwa hano.",
"Delete your whole diagnosis history? This cannot be undone.": "Gusiba amateka yose y'isuzuma? Ntibishobora gusubizwa inyuma.", "History cleared.": "Amateka yarasibwe.",
"Short guides from your agriculture office.": "Amabwiriza magufi aturuka ku biro by'ubuhinzi.", "No guides yet": "Nta mabwiriza ariho", "New farming tips will appear here when they are published.": "Inama nshya z'ubuhinzi zizagaragara hano zimaze gutangazwa.",
# ---- reports, notifications, profile
"Farm report": "Raporo y'umurima", "Print or save as PDF": "Print cyangwa ubike nka PDF", "Year": "Umwaka", "kg harvested": "kg zasaruwe", "income from prices entered": "amafaranga yinjiye ashingiye ku biciro wanditse",
"Crops planted": "Ibihingwa byahinzwe", "Plantings": "Ibyahinzwe", "Hectares": "Hegitari", "Kg": "Kg", "Income": "Amafaranga yinjiye", "Farm tasks": "Imirimo yo ku murima", "Type": "Ubwoko",
"{n} growth notes recorded.": "Inyandiko z'imikurire zanditswe: {n}.", "Plant problems found": "Ibibazo by'ibihingwa byabonetse", "Problem": "Ikibazo", "Times": "Inshuro", "Nothing recorded for this period.": "Nta kintu cyanditswe muri iki gihe.",
"Download your records": "Manura inyandiko zawe", "CSV files open in Excel or Google Sheets.": "Dosiye za CSV zifungurwa muri Excel cyangwa Google Sheets.",
"Reminders for tasks and harvests that are close.": "Ibyibutsa by'imirimo n'isarura biri hafi.", "Mark all as read": "Emeza ko byose byasomwe", "Read": "Byasomwe", "New": "Bishya", "Open": "Fungura",
"You are all caught up": "Nta kindi gisigaye", "Reminders appear here when a task or harvest is coming up.": "Ibyibutsa bigaragara hano iyo umurimo cyangwa isarura biri hafi.", "Name": "Amazina", "Reminders": "Ibyibutsa",
"Email me reminders for tasks and harvests": "Nyoherereze imeri y'ibyibutsa by'imirimo n'isarura", "Text (SMS) me reminders": "Nyoherereze ubutumwa bugufi (SMS) bw'ibyibutsa",
"SMS needs a phone number above. We send at most a short message a day.": "SMS isaba nimero ya telefoni iri hejuru. Twohereza ubutumwa bugufi bumwe ku munsi.", "Save profile": "Bika umwirondoro", "Profile saved.": "Umwirondoro wabitswe.",
# ---- screen-level messages
"No connection. Check your internet and try again.": "Nta murongo. Reba interineti yawe wongere ugerageze.", "Something went wrong. Please try again.": "Hari ikitagenze neza. Ongera ugerageze.",
"Your session ended. Please sign in again.": "Igihe cyawe cyararangiye. Ongera winjire.", "We could not load this page": "Ntitwabashije kugaragaza uru rupapuro", "Please try again.": "Ongera ugerageze.", "Try again": "Ongera ugerageze",
"The portal could not start. Please reload the page.": "Urubuga ntirwabashije gutangira. Ongera ufungure urupapuro.", "Empty": "Ubusa",
# ---- messages that arrive from the server (English) and are translated here
"Choose a crop from your own list.": "Hitamo igihingwa mu rutonde rwawe.", "Choose a leaf photo to analyse.": "Hitamo ifoto y'ibabi yo gusuzuma.", "Not found.": "Ntibyabonetse.",
"Send the soil and weather values as JSON.": "Ohereza ibipimo by'ubutaka n'iteganyagihe nka JSON.", "Something went wrong on the server. Please try again.": "Hari ikitagenze neza kuri seriveri. Ongera ugerageze.",
"That record was not found.": "Iyo nyandiko ntiyabonetse.", "Unsupported file type. Upload a JPG, PNG or WEBP image.": "Ubwoko bwa dosiye ntibwemewe. Shyiraho ifoto ya JPG, PNG cyangwa WEBP.",
"An account with this email already exists.": "Konti ifite iyi imeri isanzweho.", "An account with this email already exists. Sign in instead.": "Konti ifite iyi imeri isanzweho. Injira aho kuyifungura.",
"Enter a valid email address.": "Andika imeri yemewe.", "Enter a valid email address, for example name@example.com.": "Andika imeri yemewe, urugero name@example.com.", "Enter your email and password.": "Andika imeri n'ijambobanga.",
"Fix the highlighted fields.": "Kosora ibibanza byagaragajwe.", "Incorrect email or password.": "Imeri cyangwa ijambobanga si byo.", "New registrations are closed right now. Please try again later.": "Kwiyandikisha kwafunzwe ubu. Ongera ugerageze nyuma.",
"Send the form values as JSON.": "Ohereza ibyo wujuje nka JSON.", "Sign in to continue.": "Injira kugira ngo ukomeze.", "This account has been disabled. Contact the administrator.": "Iyi konti yarafunzwe. Vugana n'ubuyobozi.",
"This reset link is invalid or has expired. Request a new one.": "Uyu murongo si wo cyangwa warangije igihe. Saba undi mushya.", "Your session ended. Sign in again.": "Igihe cyawe cyararangiye. Ongera winjire.",
"Your session expired. Refresh the page and try again.": "Igihe cyawe cyarangiye. Ongera ufungure urupapuro ugerageze.", "The file is not a valid image. Upload a JPG, PNG or WEBP photo.": "Iyi dosiye si ifoto yemewe. Shyiraho ifoto ya JPG, PNG cyangwa WEBP.",
"Choose a valid year and farm.": "Hitamo umwaka n'umurima byemewe.", "Choose a valid year.": "Hitamo umwaka wemewe.", "Choose an item from the list.": "Hitamo ikintu mu rutonde.", "Choose an item from your own list.": "Hitamo ikintu mu rutonde rwawe.",
"Choose one of the listed options.": "Hitamo kimwe mu byashyizwe ku rutonde.", "Choose what to export.": "Hitamo icyo gukuramo.", "Enter a valid date.": "Andika itariki yemewe.", "Invalid.": "Ntibyemewe.",
"That date looks wrong. Check the year.": "Iyi tariki isa n'itari yo. Reba umwaka.", "That farm was not found.": "Uwo murima ntiwabonetse.", "That task was not found.": "Uwo murimo ntiwabonetse.", "This field is required.": "Iki gice kirasabwa.",
"The passwords do not match.": "Amajambobanga ntahura.", "Enter your full name (2 to 80 characters).": "Andika amazina yawe yombi (inyuguti 2 kugeza kuri 80).", "Choose a password you have not used before on this account.": "Hitamo ijambobanga utarigeze ukoresha kuri iyi konti.",
"Too many attempts. Wait a few minutes and try again.": "Wagerageje inshuro nyinshi. Tegereza iminota mike ugerageze.", "Enter a town or city name.": "Andika izina ry'umujyi.",
"Weather data is not available right now. Enter the values by hand.": "Amakuru y'iteganyagihe ntabonetse ubu. Andika imibare ukoresheje intoki.", "The location is not valid.": "Aho hantu si hemewe.",
"Weather data is not available for this location.": "Amakuru y'iteganyagihe ntabonetse kuri aha hantu.", "Enter a phone number like +250 788 123 456.": "Andika nimero ya telefoni nka +250 788 123 456.",
"Add a phone number to get SMS reminders.": "Ongeraho nimero ya telefoni kugira ngo ubone ibyibutsa bya SMS.", "Choose a language from the list.": "Hitamo ururimi mu rutonde.",
"Password must meet every rule in the checklist.": "Ijambobanga rigomba kubahiriza amategeko yose yo ku rutonde.", "Your password has been changed. Sign in with the new password.": "Ijambobanga ryawe ryahindutse. Injira ukoresheje irishya.",
"That record was not found.": "Iyo nyandiko ntiyabonetse.", "Choose a valid year and farm.": "Hitamo umwaka n'umurima byemewe.",
"Nitrogen": "Azote", "Phosphorus": "Fosifore", "Potassium": "Potasiyumu", "Temperature": "Ubushyuhe", "Humidity": "Ubuhehere", "Rainfall": "Imvura",
}

PATTERNS = r"""
const PW = { "an uppercase letter": "inyuguti nkuru", "a lowercase letter": "inyuguti ntoya", "a number": "umubare", "a symbol": "ikimenyetso" };
const pwItem = (x) => { const m = x.match(/^at least (\d+) characters$/); return m ? `nibura inyuguti ${m[1]}` : (PW[x] || x); };
const pwExtra = (x) => { const m = x.match(/^no more than (\d+) characters$/); if (m) return `kutarenza inyuguti ${m[1]}`;
  return ({ "not contain your email name": "kudafite izina ryo muri imeri yawe", "not be a commonly used password": "kutaba ijambobanga rikoreshwa na benshi" })[x] || x; };
const LBL = (x) => (window.AGRI_I18N.rw[x] || x);
window.AGRI_I18N.patterns = [
  [/^Keep this under (\d+) characters\.$/, (n) => `Koresha inyuguti zitarenze ${n}.`],
  [/^Enter a number between (.+) and (.+)\.$/, (a, b) => `Andika umubare uri hagati ya ${a} na ${b}.`],
  [/^Too many failed sign-ins\. Wait about (\d+) minutes or reset your password\.$/, (m) => `Wagerageje kwinjira inshuro nyinshi bikanga. Tegereza hafi iminota ${m} cyangwa wongere ushyireho ijambobanga.`],
  [/^Password must include (.+)\.$/, (x) => `Ijambobanga rigomba kuba rifite ${pwItem(x)}.`],
  [/^Password must (.+)\.$/, (x) => `Ijambobanga rigomba ${pwExtra(x)}.`],
  [/^If an account exists for (.+), a reset link is on its way\. It works for (\d+) minutes\.$/, (e, m) => `Niba konti ibaho kuri ${e}, umurongo wo kongera ijambobanga uraje. Ukora iminota ${m}.`],
  [/^(.+) is required\.$/, (l) => `${LBL(l)}irasabwa.`],
  [/^(.+) must be a number\.$/, (l) => `${LBL(l)} igomba kuba umubare.`],
  [/^(.+) must be between (.+) and (.+)\.$/, (l, a, b) => `${LBL(l)} igomba kuba hagati ya ${a} na ${b}.`],
  [/^The file is too large\. The limit is (.+)\.$/, (x) => `Dosiye ni nini cyane. Igipimo ntarengwa ni ${x}.`],
  [/^The image is too small \((.+)\)\. Use a photo at least (.+)\.$/, (a, b) => `Ifoto ni nto cyane (${a}). Koresha ifoto ya nibura ${b}.`],
  [/^No place found for “(.+)”\. Check the spelling or use your location\.$/, (q) => `Nta hantu hitwa “${q}” habonetse. Reba imyandikire cyangwa ukoreshe aho uri.`],
];
"""

out = Path(__file__).resolve().parent.parent / "static" / "farmer" / "i18n.js"
out.write_text("/* Kinyarwanda dictionary for the farmer portal. GENERATED by tools/build_i18n.py. DRAFT: needs review by a Kinyarwanda speaker. */\n"
               "window.AGRI_I18N = { rw: " + json.dumps(RW, ensure_ascii=False, indent=0) + ", patterns: [] };\n" + PATTERNS, encoding="utf-8")
print(len(RW), "entries ->", out)
