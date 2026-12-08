export type LanguageCode =
  | "en"
  | "hi"
  | "kn"
  | "ta"
  | "te"
  | "ml"
  | "mr"
  | "bn"
  | "gu"
  | "pa"
  | "or"
  | "as";

export interface LanguageOption {
  code: LanguageCode;
  label: string;
  nativeLabel: string;
}

export const SUPPORTED_LANGUAGES: LanguageOption[] = [
  { code: "en", label: "English", nativeLabel: "English" },
  { code: "hi", label: "Hindi", nativeLabel: "हिन्दी" },
  { code: "kn", label: "Kannada", nativeLabel: "ಕನ್ನಡ" },
  { code: "ta", label: "Tamil", nativeLabel: "தமிழ்" },
  { code: "te", label: "Telugu", nativeLabel: "తెలుగు" },
  { code: "ml", label: "Malayalam", nativeLabel: "മലയാളം" },
  { code: "mr", label: "Marathi", nativeLabel: "मराठी" },
  { code: "bn", label: "Bengali", nativeLabel: "বাংলা" },
  { code: "gu", label: "Gujarati", nativeLabel: "ગુજરાતી" },
  { code: "pa", label: "Punjabi", nativeLabel: "ਪੰਜਾਬੀ" },
  { code: "or", label: "Odia", nativeLabel: "ଓଡ଼ିଆ" },
  { code: "as", label: "Assamese", nativeLabel: "অসমীয়া" },
];

type TranslationDict = Record<string, string>;

const BASE_EN: TranslationDict = {
  brandTagline: "Direct Indian Textile Commerce with Voice AI & Visual Fabric Verification",
  shopAsBuyer: "Shop as Buyer",
  sellAsArtisan: "Sell as Artisan",
  login: "Login",
  register: "Register",
  logout: "Logout",
  home: "Home",
  catalogue: "Reference Catalogue",
  marketplace: "Artisan Listings",
  assistant: "AI Assistant",
  cart: "Cart",
  myOrders: "My Orders",
  profile: "Profile",
  verifyCloth: "Verify Cloth",
  verifyReceivedCloth: "Verify Received Cloth",
  sellProduct: "Sell a Product",
  findBuyers: "Find Buyers",
  myMoney: "My Money",
  registerCloth: "Register Cloth",
  approvals: "Approvals",
  talk: "Talk",
  upload: "Upload",
  startVoice: "Start Voice Conversation",
  endVoice: "End Conversation",
  mute: "Mute",
  unmute: "Unmute",
  speakSlower: "Speak Slower",
  repeatLast: "Repeat Last Explanation",
  askPlaceholder: "Ask in your language or type your question...",
  send: "Send",
  takePhoto: "Take / Upload Photo",
  simulatedNotice: "Simulated Escrow Mode — Demo Balances Only (No Real Bank Payments)",
  illustrationLabel: "AI-Generated Illustrative Reference (Not Verified Artisan Stock)",
  buyerAssistantRole: "WeaveID Shopping & Fabric Verification Assistant",
  sellerAssistantRole: "WeaveID Artisan Business Assistant",
};

const TRANSLATIONS: Record<LanguageCode, Partial<TranslationDict>> = {
  en: BASE_EN,
  hi: {
    brandTagline: "वॉइस एआई और फैब्रिक सत्यापन के साथ सीधा भारतीय वस्त्र बाज़ार",
    shopAsBuyer: "खरीदार के रूप में खरीदें",
    sellAsArtisan: "कारीगर के रूप में बेचें",
    login: "लॉग इन",
    register: "पंजीकरण",
    logout: "लॉग आउट",
    home: "होम",
    catalogue: "संदर्भ कैटलॉग",
    marketplace: "कारीगर उत्पाद",
    assistant: "एआई सहायक",
    cart: "कार्ट",
    myOrders: "मेरे ऑर्डर",
    profile: "प्रोफ़ाइल",
    verifyCloth: "कपड़ा जांचें",
    verifyReceivedCloth: "प्राप्त कपड़ा सत्यापित करें",
    sellProduct: "उत्पाद बेचें",
    findBuyers: "खरीदार खोजें",
    myMoney: "मेरा पैसा",
    registerCloth: "कपड़ा पंजीकृत करें",
    approvals: "मंज़ूरी",
    talk: "बात करें",
    upload: "फोटो डालें",
    startVoice: "वॉइस बातचीत शुरू करें",
    endVoice: "बातचीत बंद करें",
    mute: "म्यूट",
    unmute: "अनम्यूट",
    speakSlower: "धीरे बोलें",
    repeatLast: "फिर से समझाएं",
    askPlaceholder: "अपनी भाषा में बोलें या लिखें...",
    send: "भेजें",
    takePhoto: "फोटो खींचें / चुनें",
    simulatedNotice: "सिम्युलेटेड एस्क्रो मोड — केवल डेमो राशि (वास्तविक बैंक भुगतान नहीं)",
    buyerAssistantRole: "WeaveID खरीदारी और कपड़ा जांच सहायक",
    sellerAssistantRole: "WeaveID बुनकर व्यापार सहायक",
  },
  kn: {
    brandTagline: "ಧ್ವನಿ AI ಮತ್ತು ಬಟ್ಟೆ ಪರಿಶೀಲನೆಯೊಂದಿಗೆ ನೇರ ಭಾರತೀಯ ನೇಕಾರರ ಮಾರುಕಟ್ಟೆ",
    shopAsBuyer: "ಖರೀದಿದಾರರಾಗಿ ಶಾಪ್ ಮಾಡಿ",
    sellAsArtisan: "ನೇಕಾರರಾಗಿ ಮಾರಾಟ ಮಾಡಿ",
    login: "ಲಾಗಿನ್",
    register: "ನೋಂದಣಿ",
    home: "ಮುಖಪುಟ",
    catalogue: "ಉಲ್ಲೇಖ ಕ್ಯಾಟಲಾಗ್",
    myOrders: "ನನ್ನ ಆರ್ಡರ್‌ಗಳು",
    sellProduct: "ಉತ್ಪನ್ನ ಮಾರಿ",
    findBuyers: "ಖರೀದಿದಾರರನ್ನು ಹುಡುಕಿ",
    myMoney: "ನನ್ನ ಹಣ",
    registerCloth: "ಬಟ್ಟೆ ನೋಂದಾಯಿಸಿ",
    approvals: "ಅನುಮೋದನೆಗಳು",
    talk: "ಮಾತನಾಡಿ",
    upload: "ಫೋಟೋ ಅಪ್‌ಲೋಡ್",
    startVoice: "ಧ್ವನಿ ಮಾತುಕತೆ ಪ್ರಾರಂಭಿಸಿ",
    endVoice: "ಕರೆ ಮುಗಿಸಿ",
    speakSlower: "ನಿಧಾನವಾಗಿ ಮಾತನಾಡಿ",
    repeatLast: "ಮತ್ತೆ ವಿವರಿಸಿ",
  },
  ta: {
    shopAsBuyer: "வாங்குபவராக நுழையவும்",
    sellAsArtisan: "நெசவாளராக விற்கவும்",
    home: "முகப்பு",
    myOrders: "என் ஆர்டர்கள்",
    sellProduct: "பொருள் விற்க",
    findBuyers: "வாங்குபவர் தேடுக",
    myMoney: "என் பணம்",
    registerCloth: "துணி பதிவு",
    approvals: "ஒப்புதல்கள்",
    startVoice: "குரல் உரையாடல் தொடங்கு",
    endVoice: "அழைப்பை முடி",
  },
  te: {
    shopAsBuyer: "కొనుగోలుదారుగా షాప్ చేయండి",
    sellAsArtisan: "నేతకారుడిగా అమ్మండి",
    home: "హోమ్",
    myOrders: "నా ఆర్డర్లు",
    sellProduct: "వస్త్రం అమ్మండి",
    findBuyers: "కొనుగోలుదారులను కనుగొనండి",
    myMoney: "నా డబ్బు",
    registerCloth: "వస్త్రం నమోదు",
    approvals: "ఆమోదాలు",
    startVoice: "వాయిస్ సంభాషణ ప్రారంభించండి",
    endVoice: "కాల్ ముగించండి",
  },
  ml: {
    shopAsBuyer: "വാങ്ങുന്നയാളായി തുടങ്ങുക",
    sellAsArtisan: "നെയ്ത്തുകാരനായി വിൽക്കുക",
    home: "ഹോം",
    myOrders: "എന്റെ ഓർഡറുകൾ",
    sellProduct: "ഉൽപ്പന്നം വിൽക്കുക",
    myMoney: "എന്റെ പണം",
    startVoice: "വോയ്‌സ് സംഭാഷണം തുടങ്ങുക",
  },
  mr: {
    shopAsBuyer: "खरेदीदार म्हणून खरेदी करा",
    sellAsArtisan: "विणकर म्हणून विका",
    home: "मुख्यपृष्ठ",
    myOrders: "माझ्या ऑर्डर्स",
    sellProduct: "उत्पादन विका",
    findBuyers: "खरेदीदार शोधा",
    myMoney: "माझे पैसे",
    registerCloth: "कापड नोंदवा",
    approvals: "मंजुरी",
    startVoice: "व्हॉइस संवाद सुरू करा",
  },
  bn: {
    shopAsBuyer: "ক্রেতা হিসেবে কিনুন",
    sellAsArtisan: "তাঁতি হিসেবে বিক্রি করুন",
    home: "হোম",
    myOrders: "আমার অর্ডার",
    sellProduct: "পণ্য বিক্রি করুন",
    findBuyers: "ক্রেতা খুঁজুন",
    myMoney: "আমার টাকা",
    registerCloth: "কাপড় নিবন্ধন করুন",
    approvals: "অনুমোদন",
    startVoice: "ভয়েস কথা শুরু করুন",
  },
  gu: {
    shopAsBuyer: "ખરીદદાર તરીકે ખરીદો",
    sellAsArtisan: "કારીગર તરીકે વેચો",
    home: "હોમ",
    myOrders: "મારા ઓર્ડર",
    sellProduct: "ઉત્પાદન વેચો",
    myMoney: "મારા પૈસા",
    startVoice: "વૉઇસ વાતચીત શરૂ કરો",
  },
  pa: {
    shopAsBuyer: "ਖਰੀਦਦਾਰ ਵਜੋਂ ਖਰੀਦੋ",
    sellAsArtisan: "ਕਾਰੀਗਰ ਵਜੋਂ ਵੇਚੋ",
    home: "ਘਰ",
    myOrders: "ਮੇਰੇ ਆਰਡਰ",
    sellProduct: "ਉਤਪਾਦ ਵੇਚੋ",
    myMoney: "ਮੇਰੇ ਪੈਸੇ",
    startVoice: "ਵੌਇਸ ਗੱਲਬਾਤ ਸ਼ੁਰੂ ਕਰੋ",
  },
  or: {
    shopAsBuyer: "କ୍ରେତା ଭାବରେ କିଣନ୍ତୁ",
    sellAsArtisan: "ବୁଣାକାର ଭାବରେ ବିକ୍ରି କରନ୍ତୁ",
    home: "ମୂଳପୃଷ୍ଠା",
    myOrders: "ମୋର ଅର୍ଡର",
    sellProduct: "ସାମଗ୍ରୀ ବିକ୍ରି କରନ୍ତୁ",
    findBuyers: "କ୍ରେତା ଖୋଜନ୍ତୁ",
    myMoney: "ମୋର ଟଙ୍କା",
    registerCloth: "କପଡ଼ା ପଞ୍ଜିକରଣ",
    approvals: "ଅନୁମୋଦନ",
    startVoice: "ଭଏସ୍ କଥାବାର୍ତ୍ତା ଆରମ୍ଭ କରନ୍ତୁ",
  },
  as: {
    shopAsBuyer: "ক্ৰেতা হিচাপে কিনক",
    sellAsArtisan: "শিপিনী হিচাপে বিক্ৰী কৰক",
    home: "হোম",
    myOrders: "মোৰ অৰ্ডাৰ",
    sellProduct: "সামগ্ৰী বিক্ৰী কৰক",
    myMoney: "মোৰ টকা",
    startVoice: "ভইচ কথা-বতৰা আৰম্ভ কৰক",
  },
};

export function translate(lang: LanguageCode, key: keyof typeof BASE_EN | string): string {
  return TRANSLATIONS[lang]?.[key] || BASE_EN[key] || key;
}

export function formatINR(paise: number | null | undefined): string {
  const val = (paise ?? 0) / 100;
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: val % 1 === 0 ? 0 : 2,
  }).format(val);
}
