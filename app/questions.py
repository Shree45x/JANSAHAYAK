"""The question we ask when a fact is missing, written by us in all three languages.

These are not translated by the LLM, because a wrong word here gives a wrong decision.
"""

QUESTIONS = {
    # Used by PM-KISAN: these are about the whole family
    "owns_farm_land": {
        "en-IN": "Does your family own farm land in its own name?",
        "hi-IN": "क्या आपके परिवार के नाम पर खेती की ज़मीन है?",
        "mr-IN": "तुमच्या कुटुंबाच्या नावावर शेतजमीन आहे का?",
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
        "en-IN": "Does anyone in the household already have a gas connection?",
        "hi-IN": "क्या घर में किसी के नाम पर पहले से गैस कनेक्शन है?",
        "mr-IN": "घरात कोणाच्या नावावर आधीच गॅस कनेक्शन आहे का?",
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