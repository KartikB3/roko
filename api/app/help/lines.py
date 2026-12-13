"""Everything Roko says in the help line and on calls it makes for a person.

Two audiences: the person (P_ lines) and the office, employer or family member Roko calls
(O_ lines). Code picks every line; a model never writes one. Lines that carry words the
person gave pass the outgoing-line check (outcall/guard.py) before they are spoken.
Marathi is given for the person's main lines and falls back to Hindi elsewhere; a native
speaker should check the Marathi before recording. Kannada and Telugu live in
lines_south.py and fall back to English, not Hindi.
"""
from __future__ import annotations

LINES: dict[str, dict[str, str]] = {
    # ---------- to the person ----------
    "P_GREET": {
        "hi": "नमस्ते, मैं रोको हूँ, एक AI सहायक। यह एक स्वतंत्र डेमो सेवा है। किसी भी भाषा में बताइए क्या हुआ, मैं सही दफ़्तर को आपके लिए फ़ोन करूँगा: पैसे गए हों तो आपका बैंक, मैसेज नकली लगे तो असली दफ़्तर, पैसे न देने वाला मालिक, या कोई धमका रहा हो तो आपका परिवार।",
        "en": "Hello, I'm Roko, an AI assistant. This is an independent demo service. Tell me in any language what happened, and I'll call the right office for you: your bank if money has gone, the real office if a message looks fake, an employer who hasn't paid, or your family if someone is threatening you.",
        "mr": "नमस्कार, मी रोको, एक AI सहाय्यक. ही एक स्वतंत्र डेमो सेवा आहे. कोणत्याही भाषेत सांगा काय झालं, मी योग्य कार्यालयाला तुमच्यासाठी फोन करेन: पैसे गेले असतील तर तुमची बँक, मेसेज खोटा वाटला तर खरं कार्यालय, पैसे न देणारा मालक, किंवा कोणी धमकी देत असेल तर तुमचं कुटुंब.",
    },
    "P_WHAT": {
        "hi": "बताइए क्या हुआ, मैं सही दफ़्तर ढूँढकर फ़ोन करूँगा। खाते से पैसे कटे हों, कोई मैसेज या कॉल शक वाला लगे, तनख़्वाह न मिली हो, या कोई धमका रहा हो: जहाँ से शुरू हुआ, वहीं से बताइए। क्या हुआ?",
        "en": "Tell me what happened, and I'll find the right office to call. Money taken from your account, a message or call you're not sure about, wages not paid, someone threatening you: start wherever it began. What happened?",
        "mr": "सांगा काय झालं, मी योग्य कार्यालय शोधून फोन करेन. खात्यातून पैसे गेले, एखादा मेसेज किंवा कॉल संशयास्पद वाटला, पगार मिळाला नाही, किंवा कोणी धमकी देतंय: जिथून सुरू झालं तिथून सांगा. काय झालं?",
    },
    "P_ABOUT": {
        "hi": "मैं रोको हूँ, एक AI सहायक, इंसान नहीं। मैं आपके लिए सही दफ़्तर को फ़ोन करता हूँ: पैसे गए हों तो आपका बैंक, मैसेज जाँचने के लिए असली दफ़्तर, पैसे न देने वाला मालिक, धमकी मिले तो आपका परिवार। मैं कभी पैसे या OTP नहीं माँगता।",
        "en": "I'm Roko, an AI assistant, not a person. I call the right office for you: your bank when money has gone, the real office to check a message, an employer who owes you, your family if you're being threatened. I never ask for money or an OTP.",
        "mr": "मी रोको, एक AI सहाय्यक, माणूस नाही. मी तुमच्यासाठी योग्य कार्यालयाला फोन करतो: पैसे गेले तर तुमची बँक, मेसेज तपासायला खरं कार्यालय, पैसे न देणारा मालक, धमकी आली तर तुमचं कुटुंब. मी कधीही पैसे किंवा OTP मागत नाही.",
    },
    "P_EXAMPLES": {
        "hi": "जैसे: \"बिजली कटने का मैसेज आया है\", \"मालिक ने तनख़्वाह नहीं दी\", या \"कोई पुलिस बनकर धमका रहा है\"। आपके साथ क्या हुआ?",
        "en": "For example: \"I got a message that my power will be cut\", \"my employer hasn't paid me\", or \"someone posing as police is threatening me\". What happened to you?",
        "mr": "जसं: \"वीज कापण्याचा मेसेज आला\", \"मालकाने पगार दिला नाही\", किंवा \"कोणी पोलीस बनून धमकावतंय\". तुमच्यासोबत काय झालं?",
    },
    "P_STORY_BYE": {
        "hi": "इस बारे में अभी मैं किसी को फ़ोन नहीं कर सकता; नए दफ़्तर जुड़ रहे हैं। पैसे गए हों, कोई मैसेज शक वाला हो, तनख़्वाह न मिली हो या कोई धमका रहा हो, तो बताइए, मैं फ़ोन करूँगा। ध्यान रखिए।",
        "en": "I can't call anyone about that one yet; new offices are being added. If money has gone, a message looks suspicious, wages are unpaid or someone is threatening you, tell me and I'll make the call. Take care.",
        "mr": "याबद्दल मी अजून कोणालाही फोन करू शकत नाही; नवी कार्यालयं जोडली जात आहेत. पैसे गेले, एखादा मेसेज संशयास्पद वाटला, पगार मिळाला नाही किंवा कोणी धमकी देतंय, तर सांगा, मी फोन करेन. काळजी घ्या.",
    },
    "P_AFTER_HELP": {
        "hi": "अगर कुछ और हुआ है, कोई और मैसेज, पैसे या धमकी, तो बताइए। नहीं तो ध्यान रखिए।",
        "en": "If anything else has happened, another message, money or a threat, tell me. If not, take care.",
        "mr": "आणखी काही झालं असेल, दुसरा मेसेज, पैसे किंवा धमकी, तर सांगा. नाहीतर काळजी घ्या.",
    },
    "P_PAY_FIRST": {
        "hi": "कोई असली इनाम, लॉटरी या नौकरी पहले पैसे नहीं माँगती। पैसे पहले माँगना ही धोखे की पहचान है। कुछ मत भेजिए।",
        "en": "No real prize, lottery or job asks you to pay first. Asking for money up front is the sign of a scam. Don't send anything.",
        "mr": "खरं बक्षीस, लॉटरी किंवा नोकरी आधी पैसे मागत नाही. आधी पैसे मागणं हीच फसवणुकीची खूण आहे. काहीही पाठवू नका.",
    },
    "P_UNCLEAR": {
        "hi": "माफ़ कीजिए, ठीक से समझ नहीं आया। एक बार फिर बताइए?",
        "en": "Sorry, I didn't catch that. Could you say it again?",
        "mr": "माफ करा, नीट समजलं नाही. पुन्हा एकदा सांगाल का?",
    },
    "P_KNOWN_SCAM": {"hi": "{answer}", "en": "{answer}", "mr": "{answer}"},
    "P_SCAM_NEXT": {
        "hi": "उस नंबर पर वापस कॉल मत कीजिए, कोई लिंक मत खोलिए, और कोई पैसा मत भेजिए।",
        "en": "Don't call that number back, don't open any link, and don't send any money.",
        "mr": "त्या नंबरवर परत फोन करू नका, कोणतीही लिंक उघडू नका, आणि पैसे पाठवू नका.",
    },
    "P_FLAG_NUMBER": {
        "hi": "मैसेज में दिया नंबर, {number}, {office} का आधिकारिक नंबर नहीं है। उस पर कॉल मत कीजिए।",
        "en": "The number in your message, {number}, is not {office}'s official number. Don't call it.",
        "mr": "मेसेजमधला नंबर, {number}, हा {office} चा अधिकृत नंबर नाही. त्यावर फोन करू नका.",
    },
    "P_ASK_SENDER": {
        "hi": "मैसेज किसके नाम से आया है? जैसे बिजली कंपनी, कोई बैंक, या कोई और?",
        "en": "Whose name is on the message? For example the electricity company, a bank, or someone else?",
        "mr": "मेसेज कोणाच्या नावाने आला आहे? उदाहरणार्थ वीज कंपनी, बँक, की आणखी कोणी?",
    },
    "P_ASK_FACT": {
        "hi": "{office} से पक्का करने के लिए आपका {label} चाहिए। यह आपके बिल पर लिखा होता है। पढ़कर बताइए, या 'पता नहीं' कहिए।",
        "en": "To check with {office}, I need your {label}. It's on your bill. Read it out, or say you don't know.",
        "mr": "{office} कडे खात्री करण्यासाठी तुमचा {label} लागेल. तो तुमच्या बिलावर असतो. वाचून सांगा, किंवा 'माहीत नाही' म्हणा.",
    },
    "P_ASK_NAME": {
        "hi": "मैं उन्हें आपका कौन-सा नाम बताऊँ? सिर्फ़ पहला नाम काफ़ी है।",
        "en": "What first name should I give them?",
        "mr": "मी त्यांना तुमचं कोणतं नाव सांगू? फक्त पहिलं नाव पुरे.",
    },
    "P_PLAN": {
        "hi": "मैं {office} के आधिकारिक नंबर {number} पर कॉल करूँगा, जो {site} पर लिखा है। बताऊँगा कि मैं {name} की तरफ़ से AI सहायक हूँ, और बस इतना पूछूँगा: {question} इसके अलावा कुछ नहीं बताऊँगा, न कोई पैसा देने की बात करूँगा। कॉल करूँ?",
        "en": "I'll call {office} on their official number {number}, from {site}. I'll say I'm an AI assistant calling for {name}, and ask only this: {question} I won't share anything else or agree to any payment. Shall I call?",
        "mr": "मी {office} च्या अधिकृत नंबर {number} वर फोन करेन, जो {site} वर दिला आहे. सांगेन की मी {name} यांच्या वतीने AI सहाय्यक आहे, आणि फक्त एवढंच विचारेन: {question} याशिवाय काहीही सांगणार नाही, पैसे देण्याचं कबूल करणार नाही. फोन करू?",
    },
    "P_PLAN_DEMO": {
        "hi": "यह डेमो है, इसलिए असली दफ़्तर की जगह कॉल डेमो ऑफ़िस पेज पर जाएगी।",
        "en": "This is a demo, so the call goes to the demo office page instead of the real office.",
        "mr": "हा डेमो आहे, म्हणून खऱ्या ऑफिसऐवजी फोन डेमो ऑफिस पेजवर जाईल.",
    },
    "P_NO_CALL": {
        "hi": "ठीक है, कॉल नहीं करूँगा। बस याद रखिए: मैसेज में दिए नंबर पर कभी भरोसा मत कीजिए।",
        "en": "Okay, I won't call. Just remember: never trust a number given in the message itself.",
        "mr": "ठीक आहे, फोन करणार नाही. फक्त लक्षात ठेवा: मेसेजमधल्या नंबरवर कधीही विश्वास ठेवू नका.",
    },
    "P_CALLING": {
        "hi": "ठीक है, मैं अभी {office} को कॉल कर रहा हूँ। लाइन पर रहिए, या फ़ोन रख दीजिए, जवाब मिलते ही मैं आपको वापस कॉल करूँगा।",
        "en": "Okay, I'm calling {office} now. Stay on the line, or hang up and I'll call you back with the answer.",
        "mr": "ठीक आहे, मी आत्ता {office} ला फोन करतोय. लाईनवर रहा, किंवा फोन ठेवा, उत्तर मिळताच मी तुम्हाला परत फोन करेन.",
    },
    "P_WAITING": {
        "hi": "अभी भी उनसे बात कर रहा हूँ, बस एक मिनट।",
        "en": "Still talking to them, just a minute.",
        "mr": "अजून त्यांच्याशी बोलतोय, एक मिनिट.",
    },
    "P_VERDICT_FAKE": {
        "hi": "{office} ने बताया: {said} यानी वह मैसेज नकली है। उस नंबर पर कॉल मत कीजिए और कोई पैसा मत भेजिए।",
        "en": "{office} said: {said} So that message is fake. Don't call that number and don't send any money.",
        "mr": "{office} ने सांगितलं: {said} म्हणजे तो मेसेज खोटा आहे. त्या नंबरवर फोन करू नका आणि पैसे पाठवू नका.",
    },
    "P_VERDICT_DUE": {
        "hi": "{office} ने बताया कि {due} पर उस मैसेज के नंबर या लिंक से पैसे मत भरिए; सिर्फ़ {office} की अपनी ऐप या वेबसाइट से भरिए।",
        "en": "{office} says {due} But don't pay through that message's number or link; pay only through {office}'s own app or website.",
        "mr": "{office} ने सांगितलं की {due} पण त्या मेसेजमधल्या नंबर किंवा लिंकवरून भरू नका; फक्त {office} च्या स्वतःच्या ॲप किंवा वेबसाइटवरून भरा.",
    },
    "P_CONFIRM_CALL": {
        "hi": "कॉल करूँ? बस हाँ या ना कहिए।",
        "en": "Shall I call? Just say yes or no.",
        "mr": "फोन करू? फक्त हो किंवा नाही सांगा.",
    },
    "P_VERDICT_PERSON": {
        "hi": "{office} कहता है कि यह बात वे सिर्फ़ खाताधारक से करेंगे। आप ख़ुद {number} पर कॉल कीजिए। तब तक उस मैसेज पर कुछ मत कीजिए।",
        "en": "{office} will only discuss this with the account holder. Please call {number} yourself. Until then, don't act on that message.",
        "mr": "{office} हे फक्त खातेदाराशी बोलेल. तुम्ही स्वतः {number} वर फोन करा. तोपर्यंत त्या मेसेजवर काहीही करू नका.",
    },
    "P_VERDICT_UNCLEAR": {
        "hi": "{office} से साफ़ जवाब नहीं मिला। फिर भी, उस मैसेज के नंबर पर कॉल या पेमेंट मत कीजिए; सिर्फ़ {number} या आधिकारिक ऐप पर भरोसा कीजिए।",
        "en": "I didn't get a clear answer from {office}. Still, don't call or pay through that message; trust only {number} or the official app.",
        "mr": "{office} कडून स्पष्ट उत्तर मिळालं नाही. तरीही त्या मेसेजवरून फोन किंवा पेमेंट करू नका; फक्त {number} किंवा अधिकृत ॲपवर विश्वास ठेवा.",
    },
    "P_NO_ANSWER": {
        "hi": "{office} ने फ़ोन नहीं उठाया। जब तक आप ख़ुद {number} पर पता न कर लें, उस मैसेज के नंबर पर कॉल या पेमेंट मत कीजिए।",
        "en": "{office} didn't pick up. Until you've checked yourself on {number}, don't call or pay through that message.",
        "mr": "{office} ने फोन उचलला नाही. तुम्ही स्वतः {number} वर खात्री करेपर्यंत त्या मेसेजवरून फोन किंवा पेमेंट करू नका.",
    },
    "P_RETRY_ASK": {
        "hi": "{office} ने फ़ोन नहीं उठाया। क्या मैं {minutes} मिनट बाद एक बार फिर कोशिश करूँ, और जवाब आपको बताऊँ? हाँ या ना कहिए।",
        "en": "{office} didn't pick up. Shall I try once more in {minutes} minutes and let you know the answer? Please say yes or no.",
        "mr": "{office} ने फोन उचलला नाही. मी {minutes} मिनिटांनी पुन्हा एकदा प्रयत्न करू का, आणि उत्तर तुम्हाला सांगू का? हो किंवा नाही सांगा.",
    },
    "P_RETRY_SET": {
        "hi": "ठीक है। {minutes} मिनट बाद मैं {office} को एक बार फिर कॉल करूँगा और जवाब आपको बताऊँगा। तब तक उस मैसेज के नंबर पर कॉल या पेमेंट मत कीजिए।",
        "en": "All right. In {minutes} minutes I'll call {office} once more and tell you the answer. Until then, don't call or pay through that message.",
        "mr": "ठीक आहे. {minutes} मिनिटांनी मी {office} ला पुन्हा एकदा फोन करेन आणि उत्तर तुम्हाला सांगेन. तोपर्यंत त्या मेसेजवरून फोन किंवा पेमेंट करू नका.",
    },
    "P_RETRY_INTRO": {
        "hi": "नमस्ते, मैं रोको हूँ। आपने जो मैसेज जाँचने को कहा था, उसके लिए मैंने {office} को फिर से कॉल किया।",
        "en": "Hello, this is Roko. About the message you asked me to check, I called {office} again.",
        "mr": "नमस्कार, मी रोको. तुम्ही जो मेसेज तपासायला सांगितला होता, त्यासाठी मी {office} ला पुन्हा फोन केला.",
    },
    "P_RETRY_FAILED": {
        "hi": "नमस्ते, मैं रोको हूँ। मैं {office} को दोबारा कॉल नहीं कर पाया। ख़ुद {number} पर पता कीजिए; तब तक उस मैसेज के नंबर पर कॉल या पेमेंट मत कीजिए।",
        "en": "Hello, this is Roko. I couldn't call {office} again. Please check yourself on {number}; until then, don't call or pay through that message.",
        "mr": "नमस्कार, मी रोको. मी {office} ला पुन्हा फोन करू शकलो नाही. स्वतः {number} वर खात्री करा; तोपर्यंत त्या मेसेजवरून फोन किंवा पेमेंट करू नका.",
    },
    "P_REFERENCE": {
        "hi": "उनका रेफ़रेंस नंबर {ref} है; SMS में भेज दिया है।",
        "en": "Their reference number is {ref}; I've sent it to you by SMS.",
        "mr": "त्यांचा रेफरन्स नंबर {ref} आहे; SMS मध्ये पाठवला आहे.",
    },
    "P_NOT_LISTED": {
        "hi": "यह नाम मेरी जाँची हुई सूची में नहीं है, इसलिए मैं उन्हें कॉल नहीं करूँगा। मैसेज में दिए नंबर पर कभी भरोसा मत कीजिए; कंपनी की अपनी वेबसाइट या बिल पर दिया नंबर ही इस्तेमाल कीजिए।",
        "en": "That organisation isn't in my checked list, so I won't call them. Never trust a number given in the message; use the one on their own website or your bill.",
        "mr": "हे नाव माझ्या तपासलेल्या यादीत नाही, म्हणून मी त्यांना फोन करणार नाही. मेसेजमधल्या नंबरवर कधीही विश्वास ठेवू नका; कंपनीच्या वेबसाइटवरचा किंवा बिलावरचा नंबरच वापरा.",
    },
    "P_UNVERIFIED": {
        "hi": "{office} का आधिकारिक नंबर मैं अभी पक्का नहीं कर पाया, इसलिए कॉल नहीं करूँगा। उनकी अपनी वेबसाइट या बिल पर दिया नंबर ही इस्तेमाल कीजिए।",
        "en": "I haven't been able to confirm {office}'s official number yet, so I won't call it. Use the number on their own website or your bill.",
        "mr": "{office} चा अधिकृत नंबर मी अजून खात्रीने तपासू शकलो नाही, म्हणून फोन करणार नाही. त्यांच्या वेबसाइटवरचा किंवा बिलावरचा नंबरच वापरा.",
    },
    "P_CANT_DIAL": {
        "hi": "माफ़ कीजिए, अभी मैं वह कॉल नहीं लगा पा रहा। {number} पर आप ख़ुद कॉल कर सकते हैं।",
        "en": "Sorry, I can't place that call right now. You can call {number} yourself.",
        "mr": "माफ करा, आत्ता मी तो फोन लावू शकत नाही. तुम्ही स्वतः {number} वर फोन करू शकता.",
    },
    "P_ANYTHING_ELSE": {
        "hi": "और कुछ? नहीं तो ध्यान रखिए।",
        "en": "Anything else? If not, take care.",
        "mr": "आणखी काही? नाहीतर काळजी घ्या.",
    },
    "P_GOODBYE": {"hi": "ध्यान रखिए। नमस्ते।", "en": "Take care. Goodbye.", "mr": "काळजी घ्या. नमस्कार."},
    "P_MONEY_GONE": {
        "hi": "पैसे कट चुके हैं, तो पहले उन्हें रोकने की कोशिश करते हैं।",
        "en": "Since the money has already gone, let's try to stop it first.",
        "mr": "पैसे गेले आहेत, तर आधी ते थांबवण्याचा प्रयत्न करूया.",
    },
    "P_FRAUD_ASK_BANK": {
        "hi": "पैसे किस बैंक के खाते से गए?",
        "en": "Which bank was the money taken from?",
        "mr": "पैसे कोणत्या बँकेच्या खात्यातून गेले?",
    },
    "P_FRAUD_ASK_AMOUNT": {
        "hi": "कितने पैसे गए, लगभग?",
        "en": "Roughly how much money went?",
        "mr": "साधारण किती पैसे गेले?",
    },
    "P_PLAN_FRAUD": {
        "hi": "मैं {office} को उनके आधिकारिक नंबर {number} पर कॉल करूँगा, जो {site} से लिया है। मैं बताऊँगा कि आपके खाते से ₹{amount} का एक पेमेंट हुआ जो आपने नहीं किया, और फिर आपको इसी कॉल पर उनसे जोड़ दूँगा, ताकि आप कार्ड और UPI ब्लॉक करवा सकें और शिकायत दर्ज करवा सकें। मैं कोई OTP या PIN कभी नहीं बताऊँगा। कॉल करूँ?",
        "en": "I'll call {office} on their official number {number}, from {site}. I'll tell them about a payment of ₹{amount} from your account that you didn't make, then connect you to them on this call, so you can get your card and UPI blocked and a complaint raised. I'll never share an OTP or PIN. Shall I call?",
        "mr": "मी {office} ला त्यांच्या अधिकृत नंबर {number} वर फोन करेन, जो {site} वरून घेतला आहे. मी सांगेन की तुमच्या खात्यातून ₹{amount} चं एक पेमेंट झालं जे तुम्ही केलं नाही, आणि मग तुम्हाला याच कॉलवर त्यांच्याशी जोडेन, म्हणजे तुम्ही कार्ड आणि UPI ब्लॉक करून तक्रार नोंदवू शकाल. मी कधीही OTP किंवा PIN सांगणार नाही. फोन करू?",
    },
    "P_JOIN_BANK": {
        "hi": "{office} से एक व्यक्ति लाइन पर है और उन्हें बात पता है। मैं आपको अभी जोड़ रहा हूँ। उनसे कहिए कि कार्ड और UPI ब्लॉक करें और शिकायत दर्ज करें। OTP या PIN उन्हें भी मत बताइए।",
        "en": "A person from {office} is on the line and knows what happened. I'm connecting you now. Ask them to block your card and UPI and to raise a complaint. Don't tell them an OTP or PIN either.",
        "mr": "{office} कडून एक व्यक्ती लाइनवर आहे आणि त्यांना काय झालं ते माहीत आहे. मी तुम्हाला आत्ता जोडतोय. त्यांना कार्ड आणि UPI ब्लॉक करायला आणि तक्रार नोंदवायला सांगा. OTP किंवा PIN त्यांनाही सांगू नका.",
    },
    "P_FRAUD_CALL_THEM": {
        "hi": "मैंने {office} को बता दिया है, पर उन्हें यह आपसे सुनना होगा। अभी {number} पर कॉल कीजिए और कहिए: अनधिकृत ट्रांज़ैक्शन, कार्ड और UPI ब्लॉक कीजिए।",
        "en": "I've told {office}, but they need to hear it from you. Please call {number} now and say: unauthorised transaction, block my card and UPI.",
        "mr": "मी {office} ला सांगितलं आहे, पण त्यांना हे तुमच्याकडून ऐकावं लागेल. आत्ता {number} वर फोन करा आणि सांगा: अनधिकृत व्यवहार, कार्ड आणि UPI ब्लॉक करा.",
    },
    "P_FRAUD_NOT_THROUGH": {
        "hi": "{office} की लाइन पर कोई व्यक्ति नहीं मिला। अभी ख़ुद {number} पर कॉल कीजिए और कहिए: अनधिकृत ट्रांज़ैक्शन, कार्ड और UPI ब्लॉक कीजिए।",
        "en": "I couldn't reach a person on {office}'s line. Please call {number} yourself now and say: unauthorised transaction, block my card and UPI.",
        "mr": "{office} च्या लाइनवर कोणी व्यक्ती मिळाली नाही. आत्ता स्वतः {number} वर फोन करा आणि सांगा: अनधिकृत व्यवहार, कार्ड आणि UPI ब्लॉक करा.",
    },
    "P_FRAUD_CLOCK": {
        "hi": "RBI के नियम: अगर आप {by} तक बैंक को बता देते हैं और आपने कोई OTP या PIN नहीं बताया, तो यह पैसा आपका नुकसान नहीं होना चाहिए। इसीलिए अभी बैंक को फ़ोन कर रहा हूँ।",
        "en": "RBI's rules: if you report this to your bank by {by} and you didn't share an OTP or PIN, you shouldn't lose this money. That's why I'm calling them now.",
        "mr": "RBI चे नियम: तुम्ही {by} पर्यंत बँकेला कळवलं आणि कोणताही OTP किंवा PIN सांगितला नसेल, तर हे पैसे तुमचं नुकसान ठरू नयेत. म्हणूनच आत्ता बँकेला फोन करतो आहे.",
    },
    "P_FRAUD_CLOCK_LATE": {
        "hi": "{days} कामकाजी दिन बीत चुके हैं। आज ही बताइए: बताने के बाद जो भी पैसा जाए, वह बैंक का नुकसान है, आपका नहीं।",
        "en": "{days} working days have passed. Report it today: anything taken after you report it is the bank's loss, not yours.",
        "mr": "{days} कामकाजाचे दिवस झाले आहेत. आजच कळवा: कळवल्यानंतर गेलेले पैसे बँकेचं नुकसान, तुमचं नाही.",
    },
    "P_FRAUD_1930": {
        "hi": "एक और काम: आज ही 1930 पर या cybercrime.gov.in पर भी शिकायत कीजिए। रकम, समय और जिसे पैसे गए उसकी जानकारी आपकी स्क्रीन पर है। मैं 1930 ख़ुद नहीं मिलाता, यह आपको करना होगा।",
        "en": "One more thing: also report it today on 1930 or cybercrime.gov.in. The amount, time and who it went to are on your screen. I don't dial 1930 myself; you'll need to do that.",
        "mr": "अजून एक: आजच 1930 वर किंवा cybercrime.gov.in वरही तक्रार करा. रक्कम, वेळ आणि पैसे कोणाला गेले ते तुमच्या स्क्रीनवर आहे. मी स्वतः 1930 लावत नाही, ते तुम्हाला करावं लागेल.",
    },
    "P_LANG_OK": {
        "hi": "ठीक है, अब हिंदी में बात करते हैं।",
        "en": "Sure, let's talk in English.",
        "mr": "ठीक आहे, आता मराठीत बोलूया.",
    },
    "P_STOP_SENSITIVE": {
        "hi": "रुकिए! OTP या PIN किसी को मत बताइए, मुझे भी नहीं।",
        "en": "Stop! Never share an OTP or PIN with anyone, not even me.",
        "mr": "थांबा! OTP किंवा PIN कोणालाही सांगू नका, मलाही नाही.",
    },
    # wages
    "W_ASK_EMPLOYER": {
        "hi": "किसके यहाँ काम किया? मालिक या कंपनी का नाम बताइए।",
        "en": "Who did you work for? Tell me the owner's or the company's name.",
        "mr": "कोणाकडे काम केलं? मालकाचं किंवा कंपनीचं नाव सांगा.",
    },
    "W_ASK_PHONE": {
        "hi": "{employer} का मोबाइल नंबर क्या है?",
        "en": "What is {employer}'s mobile number?",
        "mr": "{employer} यांचा मोबाईल नंबर काय आहे?",
    },
    "W_ASK_AMOUNT": {
        "hi": "कितने पैसे बाकी हैं, और किस महीने के?",
        "en": "How much do they owe you, and for which month?",
        "mr": "किती पैसे बाकी आहेत, आणि कोणत्या महिन्याचे?",
    },
    "W_PLAN": {
        "hi": "मैं {employer} को {phone} पर कॉल करूँगा, बताऊँगा कि मैं {name} की तरफ़ से AI सहायक हूँ, और पूछूँगा कि {period}की ₹{amount} की तनख़्वाह कब मिलेगी। यह भी बताऊँगा कि महीने की तनख़्वाह अगले महीने की 7 तारीख़ तक देनी होती है। न कोई धमकी दूँगा, न किसी बात पर हाँ कहूँगा। कॉल करूँ?",
        "en": "I'll call {employer} on {phone}, say I'm an AI assistant calling for {name}, and ask when the ₹{amount} wages{period_en} will be paid. I'll mention that monthly wages are due by the 7th of the next month. I won't threaten them or agree to anything. Shall I call?",
        "mr": "मी {employer} यांना {phone} वर फोन करेन, सांगेन की मी {name} यांच्या वतीने AI सहाय्यक आहे, आणि विचारेन की {period}चा ₹{amount} पगार कधी मिळेल. महिन्याचा पगार पुढच्या महिन्याच्या 7 तारखेपर्यंत द्यायचा असतो, हेही सांगेन. धमकी देणार नाही, कशालाही होकार देणार नाही. फोन करू?",
    },
    "W_PROMISED": {
        "hi": "{employer} ने कहा कि {date} तक पैसे दे देंगे। {next} को मैं फिर पूछूँगा। तब भी न मिले, तो आपके लिए समाधान पोर्टल पर मुफ़्त शिकायत तैयार कर दूँगा।",
        "en": "{employer} said they'll pay by {date}. I'll check again on {next}. If it still hasn't come, I'll prepare a free claim for you on the SAMADHAN portal.",
        "mr": "{employer} म्हणाले की {date} पर्यंत पैसे देतील. {next} ला मी पुन्हा विचारेन. तरीही मिळाले नाहीत, तर तुमच्यासाठी समाधान पोर्टलवर मोफत तक्रार तयार करेन.",
    },
    "W_REFUSED": {
        "hi": "{employer} ने पैसे देने से मना किया। इसके लिए सरकारी रास्ता है: समाधान पोर्टल पर मुफ़्त शिकायत। मैंने शिकायत का पूरा मज़मून लिख दिया है और आपके फ़ोन पर भेज रहा हूँ।",
        "en": "{employer} refused to pay. There's a government route for this: a free claim on the SAMADHAN portal. I've written the claim for you and I'm sending it to your phone.",
        "mr": "{employer} यांनी पैसे द्यायला नकार दिला. यासाठी सरकारी मार्ग आहे: समाधान पोर्टलवर मोफत तक्रार. मी तक्रार लिहून तुमच्या फोनवर पाठवतोय.",
    },
    "W_PAID": {
        "hi": "{employer} कहते हैं कि पैसे दे दिए गए हैं। अपना खाता देख लीजिए; न आए हों तो मुझे फिर कॉल कीजिए।",
        "en": "{employer} says the money has already been paid. Please check your account; if it hasn't arrived, call me again.",
        "mr": "{employer} म्हणतात की पैसे दिले आहेत. तुमचं खातं तपासा; आले नसतील तर मला पुन्हा फोन करा.",
    },
    "W_NO_ANSWER": {
        "hi": "{employer} ने फ़ोन नहीं उठाया। मैं कल फिर कॉल करूँगा।",
        "en": "{employer} didn't pick up. I'll call again tomorrow.",
        "mr": "{employer} यांनी फोन उचलला नाही. मी उद्या पुन्हा फोन करेन.",
    },
    "W_UNCLEAR": {
        "hi": "{employer} ने कोई तारीख़ नहीं बताई। {next} को मैं फिर पूछूँगा।",
        "en": "{employer} didn't give a date. I'll ask again on {next}.",
        "mr": "{employer} यांनी तारीख सांगितली नाही. {next} ला मी पुन्हा विचारेन.",
    },
    # threats
    "T_SAFETY": {
        "hi": "क्या वह आदमी अभी भी आपसे फ़ोन या वीडियो कॉल पर है?",
        "en": "Is that person still on the phone or a video call with you?",
        "mr": "तो माणूस अजून तुमच्याशी फोन किंवा व्हिडिओ कॉलवर आहे का?",
    },
    "T_ASK_NUMBER": {
        "hi": "उनका मोबाइल नंबर बताइए।",
        "en": "What's their mobile number?",
        "mr": "त्यांचा मोबाईल नंबर सांगा.",
    },
    "T_HANG_UP": {
        "hi": "अभी वह कॉल काट दीजिए। मैं आपके साथ हूँ।",
        "en": "Hang up that call now. I'm here with you.",
        "mr": "आत्ता तो कॉल कट करा. मी तुमच्यासोबत आहे.",
    },
    "T_ASK_FAMILY": {
        "hi": "मैं परिवार में किसे बुलाऊँ जो अभी आपके साथ रहे? उनका रिश्ता और मोबाइल नंबर बताइए।",
        "en": "Who in your family should I call to be with you right now? Tell me who they are and their mobile number.",
        "mr": "मी कुटुंबातील कोणाला बोलवू जे आत्ता तुमच्यासोबत राहतील? ते कोण आहेत आणि त्यांचा मोबाईल नंबर सांगा.",
    },
    "T_PLAN": {
        "hi": "मैं आपकी {relation} को {phone} पर कॉल करके बताऊँगा कि आपको धमकी भरा कॉल आया है और आपको उनकी ज़रूरत है। और कुछ नहीं बताऊँगा। कॉल करूँ?",
        "en": "I'll call your {relation} on {phone} and tell them you got a threatening call and need them now. Nothing else. Shall I call?",
        "mr": "मी तुमच्या {relation} ला {phone} वर फोन करून सांगेन की तुम्हाला धमकीचा कॉल आला आहे आणि तुम्हाला त्यांची गरज आहे. बाकी काही सांगणार नाही. फोन करू?",
    },
    "T_JOINING": {
        "hi": "आपकी {relation} लाइन पर हैं। मैं उन्हें अभी इसी कॉल पर जोड़ रहा हूँ, फिर मैं हट जाऊँगा। ख़तरा लगे तो ख़ुद 112 पर कॉल कीजिए।",
        "en": "Your {relation} is on the line. I'm joining them to this call now, then I'll step out. If you feel in danger, call 112 yourself.",
        "mr": "तुमच्या {relation} लाइनवर आहेत. मी त्यांना आत्ता याच कॉलवर जोडतोय, मग मी बाजूला होईन. धोका वाटला तर स्वतः 112 वर फोन करा.",
    },
    "P_JOIN_OFFICE": {
        "hi": "{office} आपसे सीधे बात करना चाहता है। मैं आपको अभी उनसे जोड़ रहा हूँ। याद रखिए: OTP या PIN किसी को मत बताइए, उन्हें भी नहीं।",
        "en": "{office} wants to speak to you directly. I'm connecting you to them now. Remember: never tell anyone an OTP or PIN, not even them.",
        "mr": "{office} तुमच्याशी थेट बोलू इच्छितं. मी तुम्हाला आत्ता त्यांच्याशी जोडतोय. लक्षात ठेवा: OTP किंवा PIN कोणालाही सांगू नका, त्यांनाही नाही.",
    },
    "P_HANDOFF": {
        "hi": "मैं आपको अभी हमारी टीम के एक व्यक्ति से जोड़ रहा हूँ। उन्हें आपकी बात पहले से पता होगी।",
        "en": "I'm connecting you to a person on our team now. They'll already know what you told me.",
        "mr": "मी तुम्हाला आत्ता आमच्या टीममधील एका व्यक्तीशी जोडतोय. तुम्ही सांगितलेलं त्यांना आधीच माहीत असेल.",
    },
    "P_HANDOFF_SAVED": {
        "hi": "इस डेमो लाइन पर अभी कोई व्यक्ति नहीं है जिससे मैं आपको जोड़ सकूँ। आपकी सारी बात सेव है। अगर पैसे गए हैं तो 1930 पर, और ख़तरा हो तो 112 पर ख़ुद कॉल कीजिए।",
        "en": "There's no person on duty on this demo line to connect you to. Everything you said is saved. If money was taken, call 1930 yourself; if you're in danger, call 112.",
        "mr": "या डेमो लाइनवर आत्ता तुम्हाला जोडण्यासाठी कोणी व्यक्ती नाही. तुम्ही सांगितलेलं सगळं सेव्ह आहे. पैसे गेले असतील तर स्वतः 1930 वर, आणि धोका असेल तर 112 वर फोन करा.",
    },
    "T_COMING": {
        "hi": "आपकी {relation} ने कहा कि वे अभी आपको कॉल कर रही हैं। उस दूसरे नंबर का फ़ोन मत उठाइए। ख़तरा लगे तो ख़ुद 112 पर कॉल कीजिए, और शिकायत के लिए 1930 पर।",
        "en": "Your {relation} said they're calling you right now. Don't pick up that other number. If you feel in danger, call 112 yourself; to report it, call 1930.",
        "mr": "तुमच्या {relation} ने सांगितलं की ते आत्ता तुम्हाला फोन करत आहेत. त्या दुसऱ्या नंबरचा फोन उचलू नका. धोका वाटला तर स्वतः 112 वर फोन करा, आणि तक्रारीसाठी 1930 वर.",
    },
    "T_NOT_REACHED": {
        "hi": "आपकी {relation} से बात नहीं हो पाई। किसी और का नंबर बताइए, या ख़तरा लगे तो ख़ुद 112 पर कॉल कीजिए।",
        "en": "I couldn't reach your {relation}. Give me someone else's number, or if you feel in danger, call 112 yourself.",
        "mr": "तुमच्या {relation} शी बोलणं झालं नाही. दुसऱ्या कोणाचा नंबर सांगा, किंवा धोका वाटला तर स्वतः 112 वर फोन करा.",
    },
    "T_ON_YOUR_OWN": {
        "hi": "ठीक है। ख़तरा लगे तो ख़ुद 112 पर कॉल कीजिए, और शिकायत के लिए 1930 पर। उस नंबर का कोई कॉल मत उठाइए।",
        "en": "Okay. If you feel in danger, call 112 yourself, and to report it, call 1930. Don't take any more calls from that number.",
        "mr": "ठीक आहे. धोका वाटला तर स्वतः 112 वर फोन करा, आणि तक्रारीसाठी 1930 वर. त्या नंबरचा कोणताही कॉल उचलू नका.",
    },

    # ---------- to the office, employer or family member ----------
    "O_INTRO": {
        "hi": "नमस्ते। मैं रोको हूँ, एक AI सहायक, और {name} की तरफ़ से कॉल कर रहा हूँ, जो आपके ग्राहक हैं। मेरा बस एक सवाल है।",
        "en": "Hello. I'm Roko, an AI assistant, calling on behalf of {name}, one of your customers. I have just one question.",
    },
    "O_INTRO_EMPLOYER": {
        "hi": "नमस्ते। मैं रोको हूँ, एक AI सहायक, और {name} की तरफ़ से कॉल कर रहा हूँ, जिन्होंने आपके यहाँ काम किया है। मेरा बस एक सवाल है।",
        "en": "Hello. I'm Roko, an AI assistant, calling on behalf of {name}, who has worked for you. I have just one question.",
    },
    "O_INTRO_FAMILY": {
        "hi": "नमस्ते। मैं रोको हूँ, एक AI सहायक। {name} ने मुझसे आपको कॉल करने को कहा है।",
        "en": "Hello. I'm Roko, an AI assistant. {name} asked me to call you.",
    },
    "O_CLARIFY": {
        "hi": "माफ़ कीजिए, पक्का करने के लिए: {question} हाँ या ना काफ़ी है।",
        "en": "Sorry, just to confirm: {question} A yes or no is enough.",
    },
    "O_CLARIFY_WAGES": {
        "hi": "माफ़ कीजिए, बस इतना बता दीजिए: किस तारीख़ तक पैसे मिल जाएँगे?",
        "en": "Sorry, could you just tell me by which date the money will be paid?",
    },
    "O_CANT_SHARE": {
        "hi": "माफ़ कीजिए, मैं OTP, PIN या पहचान से जुड़ी कोई जानकारी नहीं दे सकता। अगर ज़रूरी है तो {name} ख़ुद आपसे बात करेंगे।",
        "en": "Sorry, I can't share an OTP, PIN or identity details. If that's needed, {name} will speak to you directly.",
    },
    "O_CANT_AGREE": {
        "hi": "माफ़ कीजिए, मैं {name} की तरफ़ से न पैसों का लेन-देन कर सकता हूँ, न किसी बात पर हामी भर सकता हूँ। मुझे बस इतना जानना है: {question}",
        "en": "Sorry, I can't handle any money or say yes to anything for {name}. I only need to know: {question}",
    },
    "O_WHO": {
        "hi": "मैं रोको हूँ, एक AI सहायक, कोई इंसान नहीं। {name} ने मुझसे यह कॉल करने को कहा है। {question}",
        "en": "I'm Roko, an AI assistant, not a person. {name} asked me to make this call. {question}",
    },
    "O_HOLD_OK": {"hi": "जी, मैं रुकता हूँ।", "en": "Sure, I'll hold."},
    "O_HELLO": {"hi": "हैलो? क्या आप सुन पा रहे हैं? {question}", "en": "Hello? Can you hear me? {question}"},
    "O_REF_ASK": {
        "hi": "धन्यवाद। क्या इस बात का कोई रेफ़रेंस नंबर मिल सकता है?",
        "en": "Thank you. Could I have a reference number for this?",
    },
    "O_INTRO_FRAUD": {
        "hi": "नमस्ते। मैं रोको हूँ, एक AI सहायक, और {name} की तरफ़ से कॉल कर रहा हूँ, जो आपके ग्राहक हैं। वे अपने खाते से ₹{amount} के एक पेमेंट की शिकायत करना चाहते हैं जो उन्होंने नहीं किया{when}।",
        "en": "Hello. I'm Roko, an AI assistant, calling on behalf of {name}, one of your customers. They are reporting a payment of ₹{amount} from their account that they didn't make{when}.",
    },
    "O_FRAUD_CONNECTING": {
        "hi": "मैं उन्हें अभी इसी कॉल पर आपसे जोड़ रहा हूँ, कृपया लाइन पर रहिए।",
        "en": "I'm connecting them to you on this call now; please stay on the line.",
    },
    "O_FRAUD_THEY_CALL": {
        "hi": "वे आपको इसी नंबर पर अभी ख़ुद कॉल करेंगे। धन्यवाद।",
        "en": "They will call you on this number themselves right away. Thank you.",
    },
    "O_CONNECTING": {
        "hi": "धन्यवाद। मैं आपको अभी {name} से इसी कॉल पर जोड़ रहा हूँ, लाइन पर रहिए।",
        "en": "Thank you. I'm connecting you to {name} on this call now; please stay on the line.",
    },
    "O_BRING_PERSON": {
        "hi": "ठीक है। एक मिनट रुकिए, मैं {name} को इसी कॉल पर जोड़ रहा हूँ।",
        "en": "Understood. One moment please, I'm bringing {name} onto this call.",
    },
    "O_BYE": {"hi": "बहुत धन्यवाद, बस इतना ही था। नमस्ते।", "en": "Thank you very much, that's all. Goodbye."},
    "O_SAFE": {
        "hi": "माफ़ कीजिए, यह वाक्य मैं नहीं बोल सकता। मेरा सवाल बस इतना है: {question}",
        "en": "Sorry, I can't say that. My only question is: {question}",
    },
}

# What Roko asks the office, per kind of question. "{fact}" is the detail the person approved.
QUESTIONS: dict[str, dict[str, str]] = {
    "pending_dues": {
        "hi": "{label_hi} {fact} पर कोई बकाया बिल या कनेक्शन काटने का नोटिस है क्या?",
        "en": "is there any unpaid bill or disconnection notice on {label_en} {fact}?",
        "mr": "{label_mr} {fact} वर काही थकबाकी किंवा वीज तोडण्याची नोटीस आहे का?",
    },
    "sender_general": {
        "hi": "क्या {office} किसी निजी मोबाइल नंबर से बिल या कनेक्शन काटने के मैसेज भेजता है?",
        "en": "does {office} send bill or disconnection messages from a personal mobile number?",
        "mr": "{office} कोणत्या खासगी मोबाईल नंबरवरून बिल किंवा वीज तोडण्याचे मेसेज पाठवते का?",
    },
    "kyc": {
        "hi": "जिस खाते के आख़िरी अंक {fact} हैं, उस पर KYC बाकी है या खाता बंद होने का कोई नोटिस है क्या?",
        "en": "is KYC pending, or is there a notice to block the account ending {fact}?",
        "mr": "ज्या खात्याचे शेवटचे अंक {fact} आहेत, त्यावर KYC बाकी आहे का किंवा खातं बंद होण्याची नोटीस आहे का?",
    },
    "kyc_general": {
        "hi": "क्या {office} SMS में लिंक भेजकर KYC अपडेट करने या खाता बंद होने की बात कहता है?",
        "en": "does {office} send SMS links asking customers to update KYC or face an account block?",
        "mr": "{office} SMS मध्ये लिंक पाठवून KYC अपडेट करायला किंवा खातं बंद होईल असं सांगते का?",
    },
    "parcel": {
        "hi": "ट्रैकिंग नंबर {fact} वाला कोई पार्सल रुका है क्या, और क्या उसे छुड़ाने के लिए कोई पैसा देना है?",
        "en": "is a parcel with tracking number {fact} being held, and is any payment needed to release it?",
        "mr": "ट्रॅकिंग नंबर {fact} असलेलं पार्सल अडकलं आहे का, आणि ते सोडवण्यासाठी पैसे भरायचे आहेत का?",
    },
    "parcel_general": {
        "hi": "क्या {office} SMS में लिंक भेजकर पार्सल छुड़ाने के लिए पैसे माँगता है?",
        "en": "does {office} ask for payment through an SMS link to release a parcel?",
        "mr": "{office} पार्सल सोडवण्यासाठी SMS लिंकवरून पैसे मागते का?",
    },
    "sim_general": {
        "hi": "क्या {office} नंबर बंद होने की बात कहकर किसी निजी नंबर से कॉल या मैसेज करता है?",
        "en": "does {office} call or message from a personal number saying a SIM will be blocked?",
        "mr": "{office} सिम बंद होईल असं सांगून खासगी नंबरवरून फोन किंवा मेसेज करते का?",
    },
    "wages": {
        "hi": "{period}की ₹{amount} की तनख़्वाह {name} को किस तारीख़ तक मिल जाएगी? बता दूँ कि महीने की तनख़्वाह अगले महीने की 7 तारीख़ तक देनी होती है।",
        "en": "by which date will {name} get the ₹{amount} wages{period_en}? For reference, monthly wages are due by the 7th of the following month.",
        "mr": "{period}चा ₹{amount} पगार {name} यांना कोणत्या तारखेपर्यंत मिळेल? महिन्याचा पगार पुढच्या महिन्याच्या 7 तारखेपर्यंत द्यायचा असतो.",
    },
    "family": {
        "hi": "{name} को अभी किसी ने {who_hi}धमकी भरा कॉल किया है, और वे चाहते हैं कि आप उनके साथ रहें। वे सुरक्षित हैं पर डरे हुए हैं। क्या आप अभी उन्हें कॉल कर सकते हैं या उनके पास जा सकते हैं?",
        "en": "{name} just got a threatening call {who_en}and wants you with them. They're safe but scared. Can you call them or go to them right now?",
        "mr": "{name} यांना आत्ता कोणीतरी {who_mr}धमकीचा फोन केला आहे, आणि तुम्ही त्यांच्यासोबत असावं असं त्यांना वाटतं. ते सुरक्षित आहेत पण घाबरले आहेत. तुम्ही आत्ता त्यांना फोन करू शकता किंवा त्यांच्याकडे जाऊ शकता का?",
    },
}

QUESTIONS["shop_general"] = {
    "en": "does {office} ask customers to pay, or to share an OTP, through a link or a personal phone number?",
    "hi": "क्या {office} ग्राहकों से किसी लिंक या निजी फ़ोन नंबर के ज़रिए पैसे या OTP माँगता है?",
    "mr": "{office} ग्राहकांकडून एखाद्या लिंकवरून किंवा खासगी फोन नंबरवरून पैसे किंवा OTP मागतं का?",
    "kn": "{office} ಗ್ರಾಹಕರಿಂದ ಲಿಂಕ್ ಅಥವಾ ಖಾಸಗಿ ಫೋನ್ ನಂಬರ್ ಮೂಲಕ ಹಣ ಅಥವಾ OTP ಕೇಳುತ್ತದೆಯಾ?",
    "te": "{office} కస్టమర్ల నుండి లింక్ లేదా వ్యక్తిగత ఫోన్ నంబర్ ద్వారా డబ్బు లేదా OTP అడుగుతుందా?",
}

LABELS = {
    "consumer_number": {"hi": "कंज़्यूमर नंबर", "en": "consumer number", "mr": "ग्राहक क्रमांक"},
    "account_last4": {"hi": "खाते के आख़िरी 4 अंक", "en": "last 4 digits of the account", "mr": "खात्याचे शेवटचे 4 अंक"},
    "tracking_number": {"hi": "ट्रैकिंग नंबर", "en": "tracking number", "mr": "ट्रॅकिंग नंबर"},
}

# What the office's answer means, said back to the person ({said} in P_VERDICT_FAKE).
SAID_NO = {
    "pending_dues": {"hi": "कोई बकाया बिल या नोटिस नहीं है।", "en": "there's no unpaid bill or notice.",
                     "mr": "कोणतीही थकबाकी किंवा नोटीस नाही."},
    "sender_general": {"hi": "वे निजी नंबर से ऐसे मैसेज नहीं भेजते।", "en": "they don't send such messages from personal numbers.",
                       "mr": "ते खासगी नंबरवरून असे मेसेज पाठवत नाहीत."},
    "kyc": {"hi": "KYC बाकी नहीं है और खाता बंद होने का कोई नोटिस नहीं है।", "en": "KYC isn't pending and there's no block notice.",
            "mr": "KYC बाकी नाही आणि खातं बंद होण्याची नोटीस नाही."},
    "kyc_general": {"hi": "वे SMS लिंक से KYC नहीं माँगते।", "en": "they don't ask for KYC through SMS links.",
                    "mr": "ते SMS लिंकवरून KYC मागत नाहीत."},
    "parcel": {"hi": "ऐसा कोई पार्सल नहीं रुका है।", "en": "no such parcel is being held.", "mr": "असं कोणतंही पार्सल अडकलेलं नाही."},
    "parcel_general": {"hi": "वे SMS लिंक से पैसे नहीं माँगते।", "en": "they don't ask for payment through SMS links.",
                       "mr": "ते SMS लिंकवरून पैसे मागत नाहीत."},
    "sim_general": {"hi": "वे निजी नंबर से ऐसे कॉल या मैसेज नहीं करते।", "en": "they don't call or message from personal numbers about that.",
                    "mr": "ते खासगी नंबरवरून असे फोन किंवा मेसेज करत नाहीत."},
}

SAID_NO["shop_general"] = {
    "en": "they never ask for payment or an OTP through links or personal numbers.",
    "hi": "वे लिंक या निजी नंबर से कभी पैसे या OTP नहीं माँगते।",
    "mr": "ते लिंक किंवा खासगी नंबरवरून कधीच पैसे किंवा OTP मागत नाहीत.",
    "kn": "ಅವರು ಲಿಂಕ್ ಅಥವಾ ಖಾಸಗಿ ನಂಬರ್ ಮೂಲಕ ಎಂದಿಗೂ ಹಣ ಅಥವಾ OTP ಕೇಳುವುದಿಲ್ಲ.",
    "te": "వారు లింక్ లేదా వ్యక్తిగత నంబర్ ద్వారా ఎప్పుడూ డబ్బు గానీ OTP గానీ అడగరు.",
}


MONTHS = {
    "january": ("जनवरी", "January"), "february": ("फ़रवरी", "February"), "march": ("मार्च", "March"),
    "april": ("अप्रैल", "April"), "may": ("मई", "May"), "june": ("जून", "June"), "july": ("जुलाई", "July"),
    "august": ("अगस्त", "August"), "september": ("सितंबर", "September"), "october": ("अक्टूबर", "October"),
    "november": ("नवंबर", "November"), "december": ("दिसंबर", "December"),
}
MONTH_WORDS = {
    "january": ["january", "jan", "जनवरी", "जानेवारी"], "february": ["february", "feb", "फ़रवरी", "फरवरी", "फेब्रुवारी"],
    "march": ["march", "मार्च"], "april": ["april", "अप्रैल", "एप्रिल"], "may": ["may", "मई", "मे"],
    "june": ["june", "जून"], "july": ["july", "जुलाई", "जुलै"], "august": ["august", "अगस्त", "ऑगस्ट"],
    "september": ["september", "सितंबर", "सप्टेंबर"], "october": ["october", "अक्टूबर", "ऑक्टोबर"],
    "november": ["november", "नवंबर", "नोव्हेंबर"], "december": ["december", "दिसंबर", "डिसेंबर"],
}

RELATIONS = {
    "sister": ({"hi": "बहन", "en": "sister", "mr": "बहीण"}, ["behen", "bahen", "बहन", "didi", "दीदी", "sister", "बहीण", "ताई", "tai"]),
    "brother": ({"hi": "भाई", "en": "brother", "mr": "भाऊ"}, ["bhai", "भाई", "bhaiya", "भैया", "brother", "भाऊ", "dada", "दादा"]),
    "son": ({"hi": "बेटा", "en": "son", "mr": "मुलगा"}, ["beta", "बेटा", "son", "मुलगा", "ladka", "लड़का"]),
    "daughter": ({"hi": "बेटी", "en": "daughter", "mr": "मुलगी"}, ["beti", "बेटी", "daughter", "मुलगी"]),
    "wife": ({"hi": "पत्नी", "en": "wife", "mr": "बायको"}, ["wife", "पत्नी", "biwi", "बीवी", "बायको", "gharwali"]),
    "husband": ({"hi": "पति", "en": "husband", "mr": "नवरा"}, ["husband", "पति", "pati", "नवरा", "gharwala"]),
    "mother": ({"hi": "माँ", "en": "mother", "mr": "आई"}, ["mummy", "mumma", "maa", "माँ", "मां", "mother", "मम्मी", "आई", "aai"]),
    "father": ({"hi": "पिताजी", "en": "father", "mr": "बाबा"}, ["papa", "पापा", "father", "पिताजी", "बाबा", "baba", "dad"]),
    "friend": ({"hi": "दोस्त", "en": "friend", "mr": "मित्र"}, ["dost", "दोस्त", "friend", "मित्र", "मैत्रीण"]),
}


# ---------- Kannada and Telugu ----------
from .lines_south import (KNOWN_SOUTH, LABELS_SOUTH, MONTHS_SOUTH, QUESTIONS_SOUTH,  # noqa: E402
                          RELATIONS_SOUTH, SAID_NO_SOUTH, SOUTH, WORDS_SOUTH)

LANGS = ("hi", "en", "mr", "kn", "te", "ta", "bn")

from ..check.lines import CHECK_LINES  # noqa: E402
LINES.update(CHECK_LINES)
from .lines_kin import K_LINES, K_QUESTION  # noqa: E402   ask the real person
LINES.update(K_LINES)
QUESTIONS["family_check"] = K_QUESTION
SOUTH_LANGS = ("kn", "te")
EN_FALLBACK = ("kn", "te", "ta", "bn")   # Tamil and Bengali (beta): missing lines fall back to English   # fall back to English: Hindi is no help to a Kannada or Telugu speaker

for _table, _extra in ((LINES, SOUTH), (QUESTIONS, QUESTIONS_SOUTH), (LABELS, LABELS_SOUTH), (SAID_NO, SAID_NO_SOUTH)):
    for _k, _v in _extra.items():
        _table[_k].update(_v)
from .lines_more import MORE  # noqa: E402   Tamil and Bengali (beta)
for _k, _v in MORE.items():
    LINES[_k].update(_v)
for _rel, (_names, _words) in RELATIONS_SOUTH.items():
    RELATIONS[_rel][0].update(_names)
    RELATIONS[_rel][1].extend(_words)
for _i, _m in enumerate(MONTHS):
    MONTH_WORDS[_m].extend([MONTHS_SOUTH["kn"][_i], MONTHS_SOUTH["te"][_i]])


def pick(d: dict, lang: str):
    """The value for a language, falling back the way a listener would want."""
    if lang in d and d[lang]:
        return d[lang]
    order = ("en", "hi") if lang in EN_FALLBACK else ("hi", "en")
    return next((d[k] for k in order if d.get(k)), next(iter(d.values()), ""))


def word(key: str, lang: str, **kw) -> str:
    """Small words the flow fills in for Kannada and Telugu (WORDS_SOUTH)."""
    return WORDS_SOUTH[key][lang].format(**kw)


def month_name(month: int, lang: str) -> str:
    if lang in SOUTH_LANGS:
        return MONTHS_SOUTH[lang][month - 1]
    hi, en = list(MONTHS.values())[month - 1]
    return en if lang == "en" else hi


def known_answer(entry_id: str, known: dict) -> dict:
    """A directory entry's known answer in every language Roko speaks."""
    out = {"hi": known.get("hi") or known["en"], "en": known["en"], "mr": known.get("hi") or known["en"]}
    out.update(KNOWN_SOUTH.get(entry_id, {}))
    return out


def line(key: str, lang: str, **kw) -> str:
    text = pick(LINES[key], lang)
    return text.format(**kw) if kw else text


def question(kind: str, lang: str, **kw) -> str:
    return pick(QUESTIONS[kind], lang).format(**kw)


def label(key: str, lang: str) -> str:
    t = LABELS.get(key, {})
    return pick(t, lang) if t else key.replace("_", " ")


def relation_word(rel: str, lang: str) -> str:
    names = RELATIONS.get(rel, ({"hi": rel, "en": rel, "mr": rel}, []))[0]
    return pick(names, lang)
