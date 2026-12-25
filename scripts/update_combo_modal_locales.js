const fs = require("fs");
const path = require("path");

const dir = path.join("Nogic", "src", "locales");

const translations = {
  en: {
    modalTitle: "Recommended Combos",
    modalSubtitle: "Choose a pre-configured stack that fits your hardware.",
    searchPlaceholder: "Search models or combo names...",
    noMatches: "No combos match your search.",
  },
  ar: {
    modalTitle: "التركيبات الموصى بها",
    modalSubtitle: "اختر حزمة مُعدّة مسبقًا تناسب عتادك.",
    searchPlaceholder: "ابحث عن النماذج أو أسماء التركيبات...",
    noMatches: "لا توجد تركيبات تطابق بحثك.",
  },
  de: {
    modalTitle: "Empfohlene Kombinationen",
    modalSubtitle: "Wähle ein vorkonfiguriertes Paket, das zu deiner Hardware passt.",
    searchPlaceholder: "Modelle oder Kombinationsnamen suchen...",
    noMatches: "Keine Kombinationen entsprechen deiner Suche.",
  },
  es: {
    modalTitle: "Combinaciones recomendadas",
    modalSubtitle: "Elige una configuración predefinida que se adapte a tu hardware.",
    searchPlaceholder: "Buscar modelos o nombres de combinaciones...",
    noMatches: "Ninguna combinación coincide con tu búsqueda.",
  },
  fa: {
    modalTitle: "ترکیب‌های پیشنهادی",
    modalSubtitle: "پشته‌ای از پیش پیکربندی‌شده را انتخاب کنید که با سخت‌افزار شما سازگار است.",
    searchPlaceholder: "جستجوی مدل‌ها یا نام ترکیب‌ها...",
    noMatches: "هیچ ترکیبی با جستجوی شما مطابقت ندارد.",
  },
  fr: {
    modalTitle: "Combinaisons recommandées",
    modalSubtitle: "Choisissez une configuration prédéfinie adaptée à votre matériel.",
    searchPlaceholder: "Rechercher des modèles ou des combinaisons...",
    noMatches: "Aucune combinaison ne correspond à votre recherche.",
  },
  hi: {
    modalTitle: "अनुशंसित संयोजन",
    modalSubtitle: "अपने हार्डवेयर के अनुरूप पूर्व-कॉन्फ़िगर स्टैक चुनें।",
    searchPlaceholder: "मॉडल या संयोजन नाम खोजें...",
    noMatches: "आपकी खोज से कोई संयोजन मेल नहीं खाता।",
  },
  id: {
    modalTitle: "Kombinasi yang Direkomendasikan",
    modalSubtitle: "Pilih tumpukan terkonfigurasi yang sesuai dengan perangkat keras Anda.",
    searchPlaceholder: "Cari model atau nama kombinasi...",
    noMatches: "Tidak ada kombinasi yang cocok dengan pencarian Anda.",
  },
  it: {
    modalTitle: "Combinazioni consigliate",
    modalSubtitle: "Scegli una configurazione predefinita adatta al tuo hardware.",
    searchPlaceholder: "Cerca modelli o nomi di combinazioni...",
    noMatches: "Nessuna combinazione corrisponde alla tua ricerca.",
  },
  ja: {
    modalTitle: "おすすめの組み合わせ",
    modalSubtitle: "ハードウェアに合った構成済みのスタックを選択してください。",
    searchPlaceholder: "モデルまたは組み合わせ名を検索...",
    noMatches: "検索に一致する組み合わせはありません。",
  },
  ko: {
    modalTitle: "추천 조합",
    modalSubtitle: "하드웨어에 맞는 사전 구성된 스택을 선택하세요.",
    searchPlaceholder: "모델 또는 조합 이름 검색...",
    noMatches: "검색과 일치하는 조합이 없습니다.",
  },
  nl: {
    modalTitle: "Aanbevolen combinaties",
    modalSubtitle: "Kies een vooraf ingestelde stack die bij je hardware past.",
    searchPlaceholder: "Zoek modellen of combinatienamen...",
    noMatches: "Geen combinaties komen overeen met je zoekopdracht.",
  },
  pl: {
    modalTitle: "Zalecane zestawy",
    modalSubtitle: "Wybierz wstępnie skonfigurowany zestaw dopasowany do twojego sprzętu.",
    searchPlaceholder: "Szukaj modeli lub nazw zestawów...",
    noMatches: "Żadne zestawy nie pasują do wyszukiwania.",
  },
  pt: {
    modalTitle: "Combinações recomendadas",
    modalSubtitle: "Escolha uma configuração predefinida que se adapte ao seu hardware.",
    searchPlaceholder: "Pesquisar modelos ou nomes de combinações...",
    noMatches: "Nenhuma combinação corresponde à sua pesquisa.",
  },
  ru: {
    modalTitle: "Рекомендуемые наборы",
    modalSubtitle: "Выберите преднастроенный стек, подходящий вашему оборудованию.",
    searchPlaceholder: "Поиск моделей или названий наборов...",
    noMatches: "Нет наборов, соответствующих запросу.",
  },
  tr: {
    modalTitle: "Önerilen kombinasyonlar",
    modalSubtitle: "Donanımınıza uygun önceden yapılandırılmış bir paket seçin.",
    searchPlaceholder: "Model veya kombinasyon adı ara...",
    noMatches: "Aramanızla eşleşen kombinasyon yok.",
  },
  vi: {
    modalTitle: "Tổ hợp được đề xuất",
    modalSubtitle: "Chọn một bộ cấu hình sẵn phù hợp với phần cứng của bạn.",
    searchPlaceholder: "Tìm kiếm mô hình hoặc tên tổ hợp...",
    noMatches: "Không có tổ hợp nào khớp với tìm kiếm của bạn.",
  },
  zh: {
    modalTitle: "推荐组合",
    modalSubtitle: "选择适合您硬件的预配置方案。",
    searchPlaceholder: "搜索模型或组合名称...",
    noMatches: "没有与搜索匹配的组合。",
  },
};

for (const [locale, copy] of Object.entries(translations)) {
  const file = path.join(dir, `${locale}.json`);
  const data = JSON.parse(fs.readFileSync(file, "utf8"));
  const combos = data.settings.combos;
  delete combos.showFewer;
  const next = {};
  for (const [key, value] of Object.entries(combos)) {
    next[key] = value;
    if (key === "seeAllTiers") {
      next.modalTitle = copy.modalTitle;
      next.modalSubtitle = copy.modalSubtitle;
      next.searchPlaceholder = copy.searchPlaceholder;
      next.noMatches = copy.noMatches;
    }
  }
  data.settings.combos = next;
  fs.writeFileSync(file, `${JSON.stringify(data, null, 2)}\n`, "utf8");
  console.log(`updated ${locale}`);
}
