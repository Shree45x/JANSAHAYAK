"""The question we ask when a fact is missing, written by us in all three languages.

These are not translated by the LLM, because a wrong word here gives a wrong decision.
This file also reads the clear answers, such as "हो" or "28", without the LLM.
"""
import re

QUESTIONS = {
    # Used by PM-KISAN: these are about the whole family
    "owns_farm_land": {
        "en-IN": "Do you, your husband or wife, or your children under 18 own farm land? "
        "Do not count land in the name of a parent, brother or uncle.",
        "hi-IN": "क्या आपके, आपके पति या पत्नी के, या 18 साल से छोटे बच्चों के नाम पर "
        "खेती की ज़मीन है? माता-पिता, भाई या चाचा के नाम की ज़मीन मत गिनिए।",
        "mr-IN": "तुमच्या, तुमच्या पती किंवा पत्नीच्या, किंवा 18 वर्षांखालील मुलांच्या नावावर "
        "शेतजमीन आहे का? आई-वडील, भाऊ किंवा काकांच्या नावावरची जमीन मोजू नका.",
    },
    "land_before_feb_2019": {
        "en-IN": "Did your family own this land before 1 February 2019, or inherit it?",
        "hi-IN": "क्या यह ज़मीन 1 फ़रवरी 2019 से पहले आपके परिवार के नाम थी, या विरासत में मिली है?",
        "mr-IN": "ही जमीन 1 फेब्रुवारी 2019 पूर्वी तुमच्या कुटुंबाच्या नावावर होती का, "
        "किंवा ती वारसाहक्काने मिळाली आहे का?",
    },
    "is_institution": {
        "en-IN": "Is the land owned by an institution, such as a trust or a company?",
        "hi-IN": "क्या यह ज़मीन किसी संस्था के नाम पर है, जैसे ट्रस्ट या कंपनी?",
        "mr-IN": "ही जमीन एखाद्या संस्थेच्या नावावर आहे का, जसे ट्रस्ट किंवा कंपनी?",
    },
    "paid_income_tax": {
        "en-IN": "Did anyone in your family pay income tax last year?",
        "hi-IN": "क्या पिछले साल आपके परिवार में किसी ने इनकम टैक्स भरा था?",
        "mr-IN": "मागच्या वर्षी तुमच्या कुटुंबात कोणी इन्कम टॅक्स भरला होता का?",
    },
    "govt_employee": {
        "en-IN": "Is anyone in your family a serving or retired government employee, "
        "other than MTS, Class IV or Group D staff?",
        "hi-IN": "क्या आपके परिवार में कोई सरकारी कर्मचारी है, या सरकारी नौकरी से रिटायर हुआ है? "
        "MTS, क्लास 4 और ग्रुप D कर्मचारियों को मत गिनिए।",
        "mr-IN": "तुमच्या कुटुंबात कोणी सरकारी कर्मचारी आहे का, किंवा सरकारी नोकरीतून निवृत्त झाले आहे का? "
        "MTS, वर्ग 4 आणि गट D कर्मचारी मोजू नका.",
    },
    "pension_10000_or_more": {
        "en-IN": "Does anyone in your family get a pension of 10,000 rupees or more "
        "a month, other than retired MTS, Class IV or Group D staff?",
        "hi-IN": "क्या आपके परिवार में किसी को महीने में 10,000 रुपये या उससे ज़्यादा पेंशन मिलती है? "
        "रिटायर्ड MTS, क्लास 4 और ग्रुप D कर्मचारियों को मत गिनिए।",
        "mr-IN": "तुमच्या कुटुंबात कोणाला महिन्याला 10,000 रुपये किंवा त्यापेक्षा जास्त पेन्शन मिळते का? "
        "निवृत्त MTS, वर्ग 4 आणि गट D कर्मचारी मोजू नका.",
    },
    "registered_professional": {
        "en-IN": "Is anyone in your family a practising doctor, engineer, lawyer, "
        "chartered accountant or architect?",
        "hi-IN": "क्या आपके परिवार में कोई डॉक्टर, इंजीनियर, वकील, चार्टर्ड अकाउंटेंट "
        "या आर्किटेक्ट का काम करता है?",
        "mr-IN": "तुमच्या कुटुंबात कोणी डॉक्टर, इंजिनिअर, वकील, चार्टर्ड अकाउंटंट "
        "किंवा आर्किटेक्ट म्हणून काम करते का?",
    },
    "public_office": {
        "en-IN": "Has anyone in your family been a minister, MP, MLA, mayor, "
        "district panchayat chairperson or held a constitutional post?",
        "hi-IN": "क्या आपके परिवार में कोई कभी मंत्री, सांसद, विधायक, मेयर, "
        "ज़िला पंचायत अध्यक्ष या किसी संवैधानिक पद पर रहा है?",
        "mr-IN": "तुमच्या कुटुंबात कोणी कधी मंत्री, खासदार, आमदार, महापौर, "
        "जिल्हा परिषद अध्यक्ष किंवा संवैधानिक पदावर होते का?",
    },
    "is_nri": {
        "en-IN": "Is anyone in your family an NRI?",
        "hi-IN": "क्या आपके परिवार में कोई NRI है, यानी विदेश में रहने वाला भारतीय?",
        "mr-IN": "तुमच्या कुटुंबात कोणी NRI आहे का, म्हणजे परदेशात राहणारे भारतीय?",
    },
    # Used by Atal Pension Yojana and PMUY: these are about the person who applies
    "age": {
        "en-IN": "How old is the person who is applying?",
        "hi-IN": "आवेदन करने वाले व्यक्ति की उम्र कितनी है?",
        "mr-IN": "अर्ज करणाऱ्या व्यक्तीचे वय किती आहे?",
    },
    "gender": {
        "en-IN": "Is the person who is applying a woman?",
        "hi-IN": "क्या आवेदन कोई महिला कर रही है?",
        "mr-IN": "अर्ज करणारी व्यक्ती महिला आहे का?",
    },
    "has_bank_account": {
        "en-IN": "Does the person who is applying have a savings account in a bank or post office?",
        "hi-IN": "क्या आवेदन करने वाले व्यक्ति का बैंक या पोस्ट ऑफिस में बचत खाता है?",
        "mr-IN": "अर्ज करणाऱ्या व्यक्तीचे बँकेत किंवा पोस्ट ऑफिसमध्ये बचत खाते आहे का?",
    },
    "income_tax_payer": {
        "en-IN": "Does the person who is applying pay income tax, or did they ever pay it?",
        "hi-IN": "क्या आवेदन करने वाला व्यक्ति इनकम टैक्स भरता है, या पहले कभी भरा है?",
        "mr-IN": "अर्ज करणारी व्यक्ती इन्कम टॅक्स भरते का, किंवा पूर्वी कधी भरला आहे का?",
    },
    "has_lpg_connection": {
        "en-IN": "Does anyone on your family's ration card already have a gas connection?",
        "hi-IN": "आपके राशन कार्ड में जिनके नाम हैं, क्या उनमें से किसी के पास पहले से गैस कनेक्शन है?",
        "mr-IN": "तुमच्या रेशन कार्डवर ज्यांची नावे आहेत, त्यांपैकी कोणाकडे आधीच गॅस कनेक्शन आहे का?",
    },
    "can_sign_poor_household_declaration": {
        "en-IN": "Can you sign the poor household declaration? You cannot sign it if anyone at "
        "home earns more than 10,000 rupees a month, pays income tax or has a government job, "
        "or if you own a car, a tractor or a lot of land. The form has the full list.",
        "hi-IN": "क्या आप ग़रीब परिवार के घोषणा पत्र पर हस्ताक्षर कर सकते हैं? अगर घर में कोई महीने में "
        "10,000 रुपये से ज़्यादा कमाता है, इनकम टैक्स भरता है या सरकारी नौकरी में है, या आपके पास "
        "कार, ट्रैक्टर या बहुत ज़मीन है, तो आप हस्ताक्षर नहीं कर सकते। पूरी सूची फ़ॉर्म में है।",
        "mr-IN": "तुम्ही गरीब कुटुंबाच्या घोषणापत्रावर सही करू शकता का? घरात कोणी महिन्याला 10,000 "
        "रुपयांपेक्षा जास्त कमावत असेल, इन्कम टॅक्स भरत असेल किंवा सरकारी नोकरीत असेल, किंवा तुमच्याकडे "
        "कार, ट्रॅक्टर किंवा जास्त जमीन असेल, तर तुम्ही सही करू शकत नाही. पूर्ण यादी फॉर्ममध्ये आहे.",
    },
}

# Finds the Hindi and Marathi version from the English question
FIXED_REPLIES = {question["en-IN"]: question for question in QUESTIONS.values()}

# Finds the field from a question in any language, such as "How old is..." -> "age"
FIELD_OF_QUESTION = {
    text: field for field, question in QUESTIONS.items() for text in question.values()
}


def field_we_asked(messages: list) -> str | None:
    """Return the field the bot asked about just before the citizen's last message."""
    if len(messages) < 2:
        return None
    return FIELD_OF_QUESTION.get(messages[-2].content)


# Answers that can mean only one thing. Anything longer goes to the LLM.
YES = {"yes", "y", "yeah", "ho", "hoy", "haan", "han", "haa", "ha", "ji haan", "हो", "होय",
       "हाँ", "हां", "हा", "जी हाँ", "जी हां"}
NO = {"no", "n", "nope", "nahi", "nahin", "nai", "ji nahi", "नाही", "नाय", "नहीं", "नही", "जी नहीं"}
NOT_SURE = {"i don't know", "i do not know", "don't know", "not sure", "mahit nahi", "mahiti nahi",
            "pata nahi", "pata nahin", "माहीत नाही", "माहिती नाही", "पता नहीं", "पता नही"}


def read_short_answer(messages: list) -> dict | None:
    """Turn a clear answer into a fact, for example {"age": 28}. None means: ask the LLM.

    This is safer than an LLM, because "हो" can never be misread. It is also much faster.
    """
    field = field_we_asked(messages)
    if field is None:
        return None
    text = messages[-1].content.lower().replace("’", "'")
    answer = " ".join(re.sub(r"[.,!।]", " ", text).split())

    if answer in NOT_SURE:
        return {"not_sure": True}
    if field == "age":
        return {"age": int(answer)} if re.fullmatch(r"\d{1,3}", answer) else None
    if field == "gender":
        # The question is "Is it a woman?". A "no" does not tell us the gender.
        return {"gender": "female"} if answer in YES else None
    if answer in YES:
        return {field: True}
    if answer in NO:
        return {field: False}
    return None
