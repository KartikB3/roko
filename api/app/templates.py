"""Everything Roko says, written and reviewed per language.

The model never writes a reply; the call flow picks a line from here. Hindi and Marathi
are in Devanagari so voices pronounce them properly; English doubles as the gloss on
the officer's screen. Marathi lines should be checked by a native speaker before recording.
"""
from __future__ import annotations

LINES: dict[str, dict[str, str]] = {
    "GREET": {
        "hi": "नमस्ते, मैं रोको हूँ, एक AI सहायक। यह एक स्वतंत्र डेमो सेवा है, सरकारी हेल्पलाइन नहीं। किसी भी भाषा में बताइए, क्या हुआ?",
        "en": "Hello, I'm Roko, an AI assistant. This is an independent demo service, not a government helpline. Tell me in any language what happened.",
        "mr": "नमस्कार, मी रोको, एक AI सहाय्यक. ही एक स्वतंत्र डेमो सेवा आहे, सरकारी हेल्पलाइन नाही. कोणत्याही भाषेत सांगा, काय झालं?",
    },
    "BACKCHANNEL": {"hi": "हाँ जी, सुन रहा हूँ।", "en": "Yes, I'm listening.", "mr": "हो, ऐकतोय."},
    "REASSURE": {
        "hi": "आपने सही समय पर कॉल किया है। हम मिलकर पैसे रोकने की कोशिश करेंगे।",
        "en": "You called at the right time. Let's try to stop the money together.",
        "mr": "तुम्ही योग्य वेळी कॉल केला आहे. आपण मिळून पैसे थांबवण्याचा प्रयत्न करू.",
    },
    "SAFETY_Q": {
        "hi": "क्या कोई अभी भी आपसे OTP या पैसे माँग रहा है?",
        "en": "Is anyone still asking you for an OTP or money?",
        "mr": "कोणी अजूनही तुमच्याकडे OTP किंवा पैसे मागत आहे का?",
    },
    "SAFETY_YES": {
        "hi": "वह कॉल तुरंत काटिए। OTP, PIN या स्क्रीन शेयर किसी को मत दीजिए।",
        "en": "Hang up that call now. Don't share an OTP, PIN or your screen with anyone.",
        "mr": "तो कॉल लगेच कट करा. OTP, PIN किंवा स्क्रीन शेअर कोणालाही देऊ नका.",
    },
    "ASK_amount_inr": {"hi": "कितने पैसे कटे?", "en": "How much money was taken?", "mr": "किती पैसे गेले?"},
    "ASK_fraud_time": {
        "hi": "पैसे कब कटे? जैसे, दस मिनट पहले, या छह बजे।",
        "en": "When was the money taken? For example, ten minutes ago, or at six.",
        "mr": "पैसे कधी गेले? उदाहरणार्थ, दहा मिनिटांपूर्वी, किंवा सहा वाजता.",
    },
    "ASK_bank": {"hi": "किस बैंक के खाते से?", "en": "From which bank account?", "mr": "कोणत्या बँकेच्या खात्यातून?"},
    "ASK_transaction_ids": {
        "hi": "बैंक का SMS देखिए, उसमें 12 अंकों का UTR नंबर है। धीरे-धीरे पढ़िए।",
        "en": "Check your bank's SMS; it has a 12-digit UTR number. Please read it slowly.",
        "mr": "बँकेचा SMS पहा, त्यात 12 अंकी UTR नंबर आहे. हळूहळू वाचा.",
    },
    "ASK_scammer": {
        "hi": "पैसे किस UPI ID या फ़ोन नंबर पर गए? पता न हो तो 'पता नहीं' कहिए।",
        "en": "Which UPI ID or phone number did the money go to? If you don't know, just say so.",
        "mr": "पैसे कोणत्या UPI ID किंवा फोन नंबरवर गेले? माहीत नसेल तर 'माहीत नाही' म्हणा.",
    },
    "READBACK_amount_inr": {"hi": "मैंने सुना ₹{amount}। सही है?", "en": "I heard ₹{amount}. Is that right?", "mr": "मी ऐकलं ₹{amount}. बरोबर आहे का?"},
    "READBACK_digits": {"hi": "मैंने सुना {digits}। सही है?", "en": "I heard {digits}. Is that right?", "mr": "मी ऐकलं {digits}. बरोबर आहे का?"},
    "READBACK_upi": {"hi": "UPI ID {upi}, सही है?", "en": "UPI ID {upi}. Is that right?", "mr": "UPI ID {upi}, बरोबर आहे का?"},
    "BANK_MATCH": {
        "hi": "क्या यह वही ₹{amount} का ट्रांज़ैक्शन है जो {time} बजे {payee} को गया?",
        "en": "Is this the ₹{amount} payment to {payee} at {time}?",
        "mr": "हाच ₹{amount} चा व्यवहार आहे का, जो {time} वाजता {payee} ला गेला?",
    },
    "LOOKUP": {
        "hi": "एक सेकंड, आपके बैंक में देख रहा हूँ।",
        "en": "One second, I'm checking with your bank.",
        "mr": "एक सेकंद, तुमच्या बँकेत पाहतोय.",
    },
    "NO_MATCH": {
        "hi": "बैंक में यह ट्रांज़ैक्शन अभी नहीं मिला।",
        "en": "I couldn't find that payment at the bank yet.",
        "mr": "बँकेत हा व्यवहार अजून सापडला नाही.",
    },
    "OK": {"hi": "ठीक है।", "en": "Okay.", "mr": "ठीक आहे."},
    "TIME_UP": {
        "hi": "लाइव डेमो कॉल का समय पूरा हुआ। अब तक की जानकारी सेव कर ली है।",
        "en": "This live demo call has reached its time limit. I've saved what you told me.",
        "mr": "लाईव्ह डेमो कॉलची वेळ संपली. आतापर्यंतची माहिती सेव्ह केली आहे.",
    },
    "INVALID_transaction_ids": {
        "hi": "यह {n} अंक हुए, UTR 12 अंकों का होता है। एक बार फिर पढ़िए?",
        "en": "That's {n} digits; a UTR has 12. Could you read it again?",
        "mr": "हे {n} अंक झाले, UTR 12 अंकी असतो. पुन्हा एकदा वाचाल का?",
    },
    "INVALID_scammer_phone": {
        "hi": "यह 10 अंकों का मोबाइल नंबर नहीं लगा। एक बार फिर बताइए?",
        "en": "That didn't sound like a 10-digit mobile number. Could you say it again?",
        "mr": "हा 10 अंकी मोबाइल नंबर वाटत नाही. पुन्हा सांगाल का?",
    },
    "INVALID_scammer_upi_id": {
        "hi": "UPI ID में @ होता है, जैसे name@ybl। एक बार फिर बताइए?",
        "en": "A UPI ID has an @ in it, like name@ybl. Could you say it again?",
        "mr": "UPI ID मध्ये @ असतं, जसं name@ybl. पुन्हा सांगाल का?",
    },
    "INVALID_amount_inr": {
        "hi": "रकम ठीक से सुनाई नहीं दी। कितने रुपये कटे?",
        "en": "I didn't catch the amount. How many rupees were taken?",
        "mr": "रक्कम नीट ऐकू आली नाही. किती रुपये गेले?",
    },
    "UNCLEAR": {
        "hi": "आवाज़ कट रही है, फ़ोन मुँह के पास लाइए।",
        "en": "Your voice is breaking up; please hold the phone closer.",
        "mr": "आवाज तुटतोय, फोन तोंडाजवळ धरा.",
    },
    "KEYPAD": {
        "hi": "या बटन दबाकर नंबर डालिए, फिर # दबाइए।",
        "en": "Or type the number on the keypad, then press #.",
        "mr": "किंवा बटण दाबून नंबर टाका, मग # दाबा.",
    },
    "MOVE_ON": {
        "hi": "कोई बात नहीं, हमारी टीम इसे जाँच लेगी। आगे बढ़ते हैं।",
        "en": "No problem, our team will check it. Let's move on.",
        "mr": "हरकत नाही, आमची टीम हे तपासेल. पुढे जाऊया.",
    },
    "SUMMARY_CONSENT": {
        "hi": "तो, {when} {bank} खाते से ₹{amount}{payee_hi}गए। क्या मैं यह शिकायत अभी दर्ज कर दूँ?",
        "en": "So: ₹{amount} left your {bank} account {when}{payee_en}. Shall I file this complaint now?",
        "mr": "तर, {when} {bank} खात्यातून ₹{amount}{payee_mr}गेले. मी ही तक्रार आत्ता नोंदवू का?",
    },
    "ASK_FIX": {"hi": "ठीक है, कौन-सी जानकारी गलत है?", "en": "Okay, which detail is wrong?", "mr": "ठीक आहे, कोणती माहिती चुकीची आहे?"},
    "FILING": {"hi": "दर्ज हो रही है, लाइन पर रहिए।", "en": "Filing it now; please stay on the line.", "mr": "नोंदवत आहे, लाईनवर रहा."},
    "ACK": {
        "hi": "शिकायत दर्ज हो गई। नंबर है {ack}। SMS भी भेज दिया।",
        "en": "Your complaint is filed. The number is {ack}. I've sent it by SMS too.",
        "mr": "तक्रार नोंदवली गेली. नंबर आहे {ack}. SMS पण पाठवला.",
    },
    "ACK_NO_HOLD": {
        "hi": "बैंक ने यह पेमेंट पक्का नहीं किया, इसलिए अभी पैसे रोकने की माँग नहीं गई। एक अधिकारी आपकी शिकायत जाँचेगा।",
        "en": "The bank didn't confirm this payment, so no hold has been asked for yet. An officer will check your complaint.",
        "mr": "बँकेने हे पेमेंट निश्चित केलं नाही, म्हणून अजून पैसे थांबवण्याची मागणी केलेली नाही. एक अधिकारी तुमची तक्रार तपासेल.",
    },
    "NEXT_STEPS": {
        "hi": "अब बैंक को कॉल करके कार्ड या UPI ब्लॉक करवाइए, और 1930 पर भी शिकायत कीजिए। पैसे वापस दिलाने का वादा करने वाले कॉल पर भरोसा मत कीजिए; रोको कभी OTP या पैसे नहीं माँगता।",
        "en": "Now call your bank to block your card or UPI, and report it on 1930 too. Don't trust any call promising to recover money; Roko never asks for an OTP or money.",
        "mr": "आता बँकेला फोन करून कार्ड किंवा UPI ब्लॉक करा, आणि 1930 वरही तक्रार करा. पैसे परत मिळवून देण्याचं वचन देणाऱ्या कॉलवर विश्वास ठेवू नका; रोको कधीच OTP किंवा पैसे मागत नाही.",
    },
    "GOODBYE": {"hi": "ध्यान रखिए। नमस्ते।", "en": "Take care. Goodbye.", "mr": "काळजी घ्या. नमस्कार."},
    "STOP_SENSITIVE": {
        "hi": "रुको! OTP किसी को मत बताइए, मुझे भी नहीं।",
        "en": "Stop! Never share an OTP with anyone, not even me.",
        "mr": "थांबा! OTP कोणालाही सांगू नका, मलाही नाही.",
    },
    "HANDOFF_SAVED": {
        "hi": "इस डेमो लाइन पर अभी कोई अधिकारी नहीं है जिससे मैं आपको जोड़ सकूँ। आपकी सारी बात सेव है। अगर यह असली धोखाधड़ी है तो अभी 1930 पर ख़ुद कॉल कीजिए।",
        "en": "There's no officer on duty on this demo line to connect you to. Everything you said is saved. If this is a real fraud, call 1930 yourself now.",
        "mr": "या डेमो लाइनवर आत्ता तुम्हाला जोडण्यासाठी कोणी अधिकारी नाही. तुम्ही सांगितलेलं सगळं सेव्ह आहे. ही खरी फसवणूक असेल तर आत्ताच स्वतः 1930 वर फोन करा.",
    },
    "HANDOFF": {
        "hi": "मैं आपको अभी हमारी टीम के एक व्यक्ति से जोड़ रहा हूँ, आपको दोबारा कुछ नहीं बताना पड़ेगा।",
        "en": "I'm connecting you to a person on our team now; you won't have to repeat anything.",
        "mr": "मी तुम्हाला आत्ता आमच्या टीममधील एका व्यक्तीशी जोडतोय, तुम्हाला पुन्हा काही सांगावं लागणार नाही.",
    },
    "SILENCE_1": {"hi": "मैं सुन रहा हूँ, आराम से बताइए।", "en": "I'm listening; take your time.", "mr": "मी ऐकतोय, सावकाश सांगा."},
    "SILENCE_2": {"hi": "क्या आप लाइन पर हैं?", "en": "Are you still on the line?", "mr": "तुम्ही लाईनवर आहात का?"},
    "SILENCE_END": {
        "hi": "मैंने अब तक की जानकारी सेव कर ली है और SMS भेज दिया है। आप फिर से रोको को कॉल कर सकते हैं।",
        "en": "I've saved what you told me and sent an SMS. You can call Roko again anytime.",
        "mr": "आतापर्यंतची माहिती सेव्ह केली आहे आणि SMS पाठवला आहे. तुम्ही पुन्हा रोकोला कॉल करू शकता.",
    },
    "LIMIT": {
        "hi": "माफ़ कीजिए, आज के लाइव डेमो कॉल पूरे हो गए। रिकॉर्ड की गई कॉल देखिए।",
        "en": "Sorry, today's live demo calls are used up. Please watch a recorded call.",
        "mr": "माफ करा, आजचे लाईव्ह डेमो कॉल संपले. रेकॉर्ड केलेला कॉल पहा.",
    },
}

SMS = {
    "ACK": "ROKO (demo): Complaint {ack} recorded in the simulated system for Rs {amount} ({bank}). For a real case, also report on 1930 or cybercrime.gov.in. Roko never asks for an OTP or money.",
    "PARTIAL": "ROKO (demo): We saved the details you shared (ref {ref}). Call Roko again to finish. For a real case, also report on 1930. Roko never asks for an OTP or money.",
}

LANG_BCP47 = {"hi": "hi-IN", "en": "en-IN", "mr": "mr-IN", "kn": "kn-IN", "te": "te-IN", "ta": "ta-IN", "bn": "bn-IN"}


def line(key: str, lang: str, **kw) -> str:
    table = LINES[key]
    text = table.get(lang) or (table.get("en") if lang in ("kn", "te", "ta", "bn") else None) or table["hi"]
    return text.format(**kw) if kw else text


def gloss(key: str, **kw) -> str:
    return line(key, "en", **kw)
