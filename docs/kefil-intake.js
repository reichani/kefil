// SPDX-License-Identifier: Apache-2.0
// Kefil agent intake: the questions a visitor answers before rating an agent,
// and the self-guided scan checklists for when they do not know their agents.
//
// Pure data and one pure function (nextStep), so it runs in the browser and in
// Node for tests (tests/test_intake.py). Nothing is stored or sent: answers live
// only in the page while it is open.
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.KefilIntake = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var TOOLS = ["chatgpt", "claude", "gemini", "github_copilot", "m365_copilot", "in_app_ai", "automation", "other", "unknown"];
  var COUNTS = ["none", "1_3", "4_10", "10_plus", "unknown"];
  var AREAS = ["payments", "workspace", "automation", "business_apps", "code", "browser"];
  var DEFAULT_AREAS = ["payments", "workspace", "automation", "business_apps"];

  var TEXT = {
    tr: {
      title: "Önce: ajanlarınızı biliyor musunuz?",
      hint: "Üç kısa soru. Cevaplarınız bu sayfadan çıkmaz.",
      q1: "Ekibinizde hangi AI araçlarını kullanıyorsunuz?",
      q2: "Bunlardan kaç tanesi kendi başına bir şey yazıyor, gönderiyor ya da kaydediyor?",
      q4: "Ajanlarınızı bulmak için kısa bir tarama yapmak ister misiniz?",
      q5: "Nerelere bakalım?",
      yes: "Evet, tarayalım",
      no: "Şimdilik hayır",
      print: "Listeyi yazdır",
      tools: {
        chatgpt: "ChatGPT", claude: "Claude", gemini: "Gemini", github_copilot: "GitHub Copilot",
        m365_copilot: "Microsoft 365 Copilot", in_app_ai: "İş yazılımımın içindeki AI (CRM, muhasebe, randevu)",
        automation: "Otomasyon platformu (Zapier, Make, n8n)", other: "Diğer", unknown: "Bilmiyorum"
      },
      counts: { none: "Hiçbiri", "1_3": "1–3", "4_10": "4–10", "10_plus": "10'dan fazla", unknown: "Bilmiyorum" },
      outcome: {
        none: "Kendi başına yazan bir ajanınız yoksa bugünkü risk düşük. Yine de araçların nasıl kullanılacağına dair kısa bir kural yazmanızı öneririz. Bir ajan eklediğinizde aşağıdaki hesaplayıcıyla ona bakabilirsiniz.",
        known: "Ajanlarınızı biliyorsunuz, bu iyi bir başlangıç. Her biri için aşağıdaki hesaplayıcıya bir dönemdeki iş sayılarını (sonuçlanan, etkisinden önce yakalanan, etkisinden sonra kaçan) girip işinin ne kadar dikkatle kontrol edilmesi gerektiğine bakabilirsiniz. Hepsini birlikte haritalamak isterseniz sayfanın altından bize yazın.",
        no_scan: "Sorun değil. Aşağıdan örnek bir ajan seçip hesaplayıcının ne söylediğine bakabilirsiniz.",
        scan: "Seçtiğiniz her alan için birkaç adım var. Bulduğunuz her aracı not edin: adı, ne iş yaptığı, kimin sorumlu olduğu, işine kimin baktığı. Listeyi birlikte haritalamak isterseniz sayfanın altından bize yazın."
      },
      areas: {
        payments: {
          name: "Ödemeler ve abonelikler",
          why: "Kimsenin söylemediği AI aboneliklerini en hızlı burada bulursunuz.",
          steps: [
            "Son üç ayın şirket kartı ekstrelerini ve faturalarını açın.",
            "AI, GPT, Copilot, Claude, Gemini, \"assistant\" ya da \"automation\" geçen kalemleri işaretleyin.",
            "Tanımadığınız her yazılım aboneliğini de not edin; içinde AI özelliği olabilir.",
            "Her kalem için kimin aldığını ve ne için kullandığını sorun."
          ]
        },
        workspace: {
          name: "Google Workspace ya da Microsoft 365",
          why: "E-postanıza, takviminize ve dosyalarınıza erişen uygulamalar burada görünür.",
          steps: [
            "Yönetici paneline girin (Google Yönetici Konsolu ya da Microsoft yönetim merkezi).",
            "Üçüncü taraf uygulamaların ya da kurumsal uygulamaların listelendiği bölümü açın. Genellikle güvenlik ya da uygulama erişimi başlığı altındadır.",
            "Her uygulamanın hangi verilere erişebildiğine bakın: e-posta, takvim, sürücü, kişiler.",
            "Yazma ya da gönderme izni olanları ayrıca not edin."
          ]
        },
        automation: {
          name: "Otomasyon platformları",
          why: "Kendi kendine çalışan akışlar bir sisteme yazıyorsa birer ajandır.",
          steps: [
            "Zapier, Make, n8n ya da benzeri bir hesabınız varsa akış listesini açın.",
            "Açık olan her akış için tetikleyiciyi ve hangi sisteme yazdığını not edin.",
            "İçinde AI adımı olanları işaretleyin.",
            "Kimin kurduğunu ve son ne zaman çalıştığını yazın."
          ]
        },
        business_apps: {
          name: "İş yazılımları (CRM, muhasebe, randevu, destek)",
          why: "Bu yazılımların AI özellikleri çoğu zaman varsayılan olarak açık gelir.",
          steps: [
            "Kullandığınız her iş yazılımının ayarlarında AI, asistan ya da otomasyon bölümünü arayın.",
            "Açık olan özellikleri ve neye yazabildiklerini not edin: müşteri kaydı, fatura, randevu, yanıt.",
            "Müşteriye kendiliğinden giden bir şey varsa ayrıca işaretleyin.",
            "Bir özelliğin neden açık olduğunu bilmiyorsanız, onu da not edin."
          ]
        },
        code: {
          name: "GitHub ya da GitLab",
          why: "Kod yazan ajanlar, botlar ve zamanlanmış görevler burada görünür.",
          steps: [
            "Kuruluşunuzun ve reponuzun ayarlarında yüklü uygulamaları listeleyin.",
            "PR açan bot hesaplarını ve ajanları not edin.",
            "Zamanlanmış ya da kendiliğinden çalışan workflow'lara bakın.",
            "PR açan her ajan için bu sayfadaki hesaplayıcıyı kullanabilirsiniz."
          ]
        },
        browser: {
          name: "Tarayıcı eklentileri ve kişisel hesaplar",
          why: "Çalışanların kendi kurduğu araçları yalnız onlara sorarak öğrenebilirsiniz.",
          steps: [
            "Ekibinize kısa bir soru sorun: işiniz için hangi AI araçlarını ya da eklentileri kullanıyorsunuz?",
            "Şirket hesabıyla mı, kişisel hesapla mı kullanıldığını öğrenin.",
            "Kendi başına bir şey gönderen ya da kaydeden var mı, sorun.",
            "Bunu suçlamadan sorun: amaç listeyi tamamlamak."
          ]
        }
      }
    },
    en: {
      title: "First: do you know your agents?",
      hint: "Three short questions. Your answers never leave this page.",
      q1: "Which AI tools does your team use?",
      q2: "How many of them write, send or save something on their own?",
      q4: "Would you like to run a short scan to find your agents?",
      q5: "Where should we look?",
      yes: "Yes, let's scan",
      no: "Not now",
      print: "Print the checklist",
      tools: {
        chatgpt: "ChatGPT", claude: "Claude", gemini: "Gemini", github_copilot: "GitHub Copilot",
        m365_copilot: "Microsoft 365 Copilot", in_app_ai: "AI inside my business software (CRM, accounting, booking)",
        automation: "An automation platform (Zapier, Make, n8n)", other: "Other", unknown: "I don't know"
      },
      counts: { none: "None", "1_3": "1–3", "4_10": "4–10", "10_plus": "More than 10", unknown: "I don't know" },
      outcome: {
        none: "If no agent writes on its own, your risk today is low. A short rule on how the tools may be used is still worth writing. When you add an agent, you can check it with the calculator below.",
        known: "You know your agents, which is a good start. For each one, enter its counts for a period (closed, caught before taking effect, escaped afterwards) in the calculator below to see how carefully its work should be checked. If you want to map them all together, write to us at the bottom of the page.",
        no_scan: "No problem. Pick an example agent below and see what the calculator says.",
        scan: "Each area you chose has a few steps. Note every tool you find: its name, what it does, who is responsible, and who checks its work. If you want to map the list together, write to us at the bottom of the page."
      },
      areas: {
        payments: {
          name: "Payments and subscriptions",
          why: "The fastest way to find AI subscriptions nobody mentioned.",
          steps: [
            "Open the last three months of company card statements and invoices.",
            "Mark every line that mentions AI, GPT, Copilot, Claude, Gemini, \"assistant\" or \"automation\".",
            "Also note any software subscription you don't recognize; it may include AI features.",
            "For each line, ask who bought it and what it is used for."
          ]
        },
        workspace: {
          name: "Google Workspace or Microsoft 365",
          why: "Apps that can reach your email, calendar and files show up here.",
          steps: [
            "Sign in to the admin console (Google Admin console or the Microsoft admin center).",
            "Open the list of third-party or enterprise apps. It is usually under security or app access.",
            "Check what each app can reach: email, calendar, drive, contacts.",
            "Note separately the ones allowed to write or send."
          ]
        },
        automation: {
          name: "Automation platforms",
          why: "A flow that runs on its own and writes to a system is an agent.",
          steps: [
            "If you have a Zapier, Make, n8n or similar account, open the list of flows.",
            "For every active flow, note its trigger and the system it writes to.",
            "Mark the ones with an AI step.",
            "Write down who set it up and when it last ran."
          ]
        },
        business_apps: {
          name: "Business software (CRM, accounting, booking, support)",
          why: "AI features in these products are often switched on by default.",
          steps: [
            "In the settings of each business tool you use, look for an AI, assistant or automation section.",
            "Note the features that are on and what they can write: customer records, invoices, bookings, replies.",
            "Mark separately anything that reaches customers on its own.",
            "If you don't know why a feature is on, note that too."
          ]
        },
        code: {
          name: "GitHub or GitLab",
          why: "Coding agents, bots and scheduled jobs show up here.",
          steps: [
            "List the installed apps in your organization's and repository's settings.",
            "Note the bot accounts and agents that open pull requests.",
            "Check the workflows that are scheduled or run on their own.",
            "For each agent that opens pull requests, you can use the calculator on this page."
          ]
        },
        browser: {
          name: "Browser extensions and personal accounts",
          why: "Tools people installed themselves are only found by asking them.",
          steps: [
            "Ask your team one short question: which AI tools or extensions do you use for work?",
            "Find out whether they use a company or a personal account.",
            "Ask whether any of them send or save something on their own.",
            "Ask without blame: the aim is a complete list."
          ]
        }
      }
    }
  };

  // What the page shows next, from the answers so far.
  // answers: {tools: [..], count: "<COUNTS>" | null, scan: true | false | null}
  // returns: {askScan: bool, outcome: "none"|"known"|"no_scan"|"scan"|null}
  function nextStep(answers) {
    var tools = answers.tools || [];
    var count = answers.count || null;
    if (!count) return { askScan: false, outcome: null };
    var unsure = count === "unknown" || tools.indexOf("unknown") >= 0;
    if (!unsure) return { askScan: false, outcome: count === "none" ? "none" : "known" };
    if (answers.scan === true) return { askScan: true, outcome: "scan" };
    if (answers.scan === false) return { askScan: true, outcome: "no_scan" };
    return { askScan: true, outcome: null };
  }

  return {
    TOOLS: TOOLS, COUNTS: COUNTS, AREAS: AREAS, DEFAULT_AREAS: DEFAULT_AREAS, TEXT: TEXT, nextStep: nextStep
  };
});
