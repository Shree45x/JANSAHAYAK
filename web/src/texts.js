// Every word on the screen, in three languages. To fix a translation, change only this file.
// The codes (mr-IN, hi-IN, en-IN) are the same as in the backend.

export const LANGUAGES = [
  { code: 'mr-IN', label: 'मराठी' },
  { code: 'hi-IN', label: 'हिंदी' },
  { code: 'en-IN', label: 'English' },
]

export const TEXTS = {
  'mr-IN': {
    appName: 'जनसहायक',
    chooseLanguage: 'भाषा निवडा',
    newChat: 'नवीन चॅट',
    title: 'कोणत्या योजनेबद्दल विचारायचं आहे?',
    intro: 'योजना निवडा किंवा खाली तुमचा प्रश्न लिहा. आम्ही पात्रता तपासतो आणि अर्ज कसा करायचा ते सांगतो.',
    whatIsIt: 'माहिती सांगा',
    canIGetIt: 'मला मिळेल का?',
    askWhat: (scheme) => `${scheme} काय आहे?`,
    askEligible: (scheme) => `मला ${scheme} मिळेल का?`,
    promise: 'आम्ही आधार नंबर, OTP किंवा पैसे कधीच मागत नाही.',
    guidance: 'हे फक्त मार्गदर्शन आहे. अंतिम पात्रता संबंधित सरकारी विभाग ठरवतो.',
    message: 'तुमचा प्रश्न',
    placeholder: 'इथे लिहा…',
    send: 'पाठवा',
    thinking: 'उत्तर शोधत आहे…',
    source: 'अधिकृत माहिती',
    failed: 'उत्तर मिळालं नाही. इंटरनेट तपासा आणि पुन्हा पाठवा.',
    retry: 'पुन्हा पाठवा',
    schemesFailed: 'योजनांची यादी दिसत नाही, पण तुम्ही खाली प्रश्न विचारू शकता.',
    yes: 'हो',
    no: 'नाही',
    notSure: 'माहीत नाही',
  },
  'hi-IN': {
    appName: 'जनसहायक',
    chooseLanguage: 'भाषा चुनें',
    newChat: 'नई चैट',
    title: 'किस योजना के बारे में पूछना है?',
    intro: 'योजना चुनें या नीचे अपना सवाल लिखें। हम पात्रता जाँचते हैं और बताते हैं कि आवेदन कैसे करें।',
    whatIsIt: 'जानकारी दें',
    canIGetIt: 'क्या मुझे मिलेगी?',
    askWhat: (scheme) => `${scheme} क्या है?`,
    askEligible: (scheme) => `क्या मुझे ${scheme} मिल सकती है?`,
    promise: 'हम आधार नंबर, OTP या पैसे कभी नहीं माँगते।',
    guidance: 'यह सिर्फ़ मार्गदर्शन है। अंतिम पात्रता संबंधित सरकारी विभाग तय करता है।',
    message: 'आपका सवाल',
    placeholder: 'यहाँ लिखें…',
    send: 'भेजें',
    thinking: 'जवाब ढूँढ रहे हैं…',
    source: 'आधिकारिक जानकारी',
    failed: 'जवाब नहीं मिला। इंटरनेट जाँचें और दोबारा भेजें।',
    retry: 'दोबारा भेजें',
    schemesFailed: 'योजनाओं की सूची नहीं दिख रही, पर आप नीचे सवाल पूछ सकते हैं।',
    yes: 'हाँ',
    no: 'नहीं',
    notSure: 'पता नहीं',
  },
  'en-IN': {
    appName: 'JanSahayak',
    chooseLanguage: 'Choose a language',
    newChat: 'New chat',
    title: 'Which scheme do you want to ask about?',
    intro: 'Choose a scheme or write your question below. We check if you can get it and tell you how to apply.',
    whatIsIt: 'Tell me about it',
    canIGetIt: 'Can I get it?',
    askWhat: (scheme) => `What is ${scheme}?`,
    askEligible: (scheme) => `Can I get ${scheme}?`,
    promise: 'We never ask for your Aadhaar number, an OTP or money.',
    guidance: 'This is only guidance. The government department makes the final decision.',
    message: 'Your question',
    placeholder: 'Write here…',
    send: 'Send',
    thinking: 'Finding the answer…',
    source: 'Official information',
    failed: 'No answer came back. Check your internet and send it again.',
    retry: 'Send again',
    schemesFailed: 'The scheme list did not load, but you can still ask a question below.',
    yes: 'Yes',
    no: 'No',
    notSure: "I don't know",
  },
}

// Scheme names in Hindi and Marathi. A new scheme works without this:
// then the screen shows the English title from its OKF file.
const SCHEME_NAMES = {
  'pm-kisan': { 'mr-IN': 'पीएम किसान योजना', 'hi-IN': 'पीएम किसान योजना' },
  'atal-pension-yojana': { 'mr-IN': 'अटल पेन्शन योजना', 'hi-IN': 'अटल पेंशन योजना' },
  pmuy: { 'mr-IN': 'उज्ज्वला योजना', 'hi-IN': 'उज्ज्वला योजना' },
}

// Return the scheme's name in this language, or its English title.
export function schemeName(scheme, language) {
  return SCHEME_NAMES[scheme.id]?.[language] ?? scheme.title
}
