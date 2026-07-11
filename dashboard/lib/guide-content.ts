export type Locale = "en" | "ko";
export type GuideTab = "collector" | "operator";
export type GuideRarity = "Common" | "Rare" | "Epic" | "Legendary" | "Black Label";

export type GuideCommand = {
  command: string;
  title: string;
  description: string;
  expected: string;
  replyRequired?: boolean;
};

export type GuideInfoItem = {
  title: string;
  detail: string;
};

export type GuideInfoSection = {
  eyebrow: string;
  title: string;
  items: readonly GuideInfoItem[];
};

export type GuideProcedureItem = {
  title: string;
  action: string;
  detail: string;
  result: string;
};

export type GuideProcedureSection = {
  eyebrow: string;
  title: string;
  description: string;
  items: readonly GuideProcedureItem[];
};

export type GuideCopy = {
  brand: string;
  openBot: string;
  languageLabel: string;
  languageOptions: Record<Locale, string>;
  tabs: Record<GuideTab, string>;
  sectionNavLabel: string;
  quickStartTitle: string;
  quickStartSteps: readonly { title: string; detail: string }[];
  collector: readonly GuideCommand[];
  operator: readonly GuideCommand[];
  operatorSetup: GuideInfoSection;
  operatorPanel: GuideInfoSection;
  operatorProbability: GuideProcedureSection;
  operatorSafety: GuideInfoSection;
  galleryTitle: string;
  galleryDescription: string;
  copy: string;
  copied: string;
  copyFailed: string;
  resultLabel: string;
  referenceLabel: string;
  gradeLabel: string;
  rarityLabel: string;
  rarityValues: Record<GuideRarity, string>;
  imageUnavailableLabel: string;
  scopeTitle: string;
  scopeItems: readonly string[];
};

export function normalizeLocale(value: string | null | undefined): Locale {
  return value === "ko" ? "ko" : "en";
}

export function normalizeGuideTab(value: string | null | undefined): GuideTab {
  return value === "operator" ? "operator" : "collector";
}

export const GUIDE_CONTENT: Record<Locale, GuideCopy> = {
  en: {
    brand: "Renaiss Collector Guide",
    openBot: "Open Renaiss Pack Bot",
    languageLabel: "Language",
    languageOptions: {
      en: "English",
      ko: "Korean"
    },
    tabs: {
      collector: "Collector",
      operator: "Operator"
    },
    sectionNavLabel: "Guide sections",
    quickStartTitle: "Quick Start",
    quickStartSteps: [
      {
        title: "Open the main menu",
        detail: "Send renaiss in the community where you collect."
      },
      {
        title: "Check Renaiss Credits",
        detail: "Send renaiss credits before opening a Campaign Pack."
      },
      {
        title: "Open a Campaign Pack",
        detail: "Send renaiss open pack and choose a sealed slot."
      },
      {
        title: "Review your Collection",
        detail: "Send renaiss collection to review every unique card and its quantity in the Grouped Album Collection."
      }
    ],
    collector: [
      {
        command: "renaiss",
        title: "Open the main menu",
        description: "Choose Credits, Open Pack, Ranking, Collection, Pack Boosters, Cards, Community Drops, or Help.",
        expected: "The bot sends the interactive Renaiss menu."
      },
      {
        command: "renaiss credits",
        title: "Check Renaiss Credits",
        description: "Renaiss Credits belong to the collector inside the current community.",
        expected: "The current Renaiss Credits balance is shown."
      },
      {
        command: "renaiss open pack",
        title: "Open a Campaign Pack",
        description: "One successful Campaign Pack open spends one Renaiss Credit.",
        expected: "A sealed-slot board opens, followed by reveal frames and a v3 Slab Card image."
      },
      {
        command: "renaiss collection",
        title: "Open the Grouped Album Collection",
        description: "Every owned unique card appears once in the personal Grouped Album Collection with its quantity.",
        expected: "A summary and unspoiled single-photo or media-group gallery are sent."
      },
      {
        command: "renaiss drops",
        title: "View Community Drops",
        description: "Community Drops are community-wide card history and separate from the personal Grouped Album Collection.",
        expected: "Community drop history and period controls are shown."
      },
      {
        command: "renaiss rank",
        title: "View the Campaign ranking",
        description: "Review the current Campaign ranking for collectors in the community.",
        expected: "Collectors are ranked by the current campaign score."
      },
      {
        command: "renaiss rank all",
        title: "View the all-time ranking",
        description: "Review the all-time collector ranking for the current community.",
        expected: "Collectors are ranked by their all-time score in the community."
      },
      {
        command: "renaiss boosters",
        title: "Review Pack Boosters",
        description: "Pack Boosters affect activity Renaiss Credit chance, not card ownership.",
        expected: "Active Pack Booster bonus and expiry are shown."
      },
      {
        command: "renaiss wallet 0x1234567890abcdef1234567890abcdef12345678",
        title: "Link a display-only BNB Chain wallet",
        description: "Link a display-only BNB Chain address. No private key, signature, mint, or transaction is requested.",
        expected: "The normalized address is stored as display-only collector context."
      }
    ],
    operatorSetup: {
      eyebrow: "Setup",
      title: "Operator Setup",
      items: [
        {
          title: "Create a dedicated bot",
          detail: "Create and configure a dedicated bot in BotFather. Keep its bot token only in an ignored local environment file; never paste it into this guide, chat, or repository."
        },
        {
          title: "Choose privacy mode intentionally",
          detail: "Disable BotFather privacy mode only when group activity counting is required."
        },
        {
          title: "Start in an isolated community",
          detail: "Add the bot first to an isolated or test community and grant only the permissions required for the intended workflows."
        },
        {
          title: "Use the protected dashboard",
          detail: "Open the operations dashboard only through its password-protected route. Configure the password and session secret locally; they do not belong in the public guide."
        }
      ]
    },
    operatorPanel: {
      eyebrow: "DM controls",
      title: "DM Settings Panel",
      items: [
        {
          title: "Register your community",
          detail: "A Telegram group admin sends /allowchat in that community. A separate Renaiss superadmin approval is not required for the admin's own community."
        },
        {
          title: "Open the community picker",
          detail: "Send renaiss settings in the community to receive the handoff, then send renaiss settings in the bot's private chat (DM) and choose a community you administer."
        },
        {
          title: "Cards",
          detail: "Review the selected community's card tiers, drop chances, remaining stock, and current pack configuration."
        },
        {
          title: "Ranking",
          detail: "Open the selected community's current Campaign ranking or all-time collector ranking."
        },
        {
          title: "Winners and Collect Winners",
          detail: "Review winner history with Winners, or run the configured winner collection and settlement flow with Collect Winners."
        },
        {
          title: "Item Holders and Item Log",
          detail: "Inspect current Pack Booster holders with Item Holders and review item grant, use, and expiry events with Item Log."
        },
        {
          title: "Tier controls",
          detail: "Use Add Tier or Remove Tier to change the tier count, and Quick Add Tier to create the next tier with a guided default configuration."
        },
        {
          title: "Card Setup Guide",
          detail: "Open the exact text-command examples used to configure card names, chances, stock, and duplicate-win rules for each tier."
        },
        {
          title: "Help and refresh",
          detail: "Operator Help opens the operator command reference. Refresh Settings reloads the selected community's latest settings and panel."
        },
        {
          title: "Keep the scope visible",
          detail: "Every panel action applies only to the selected community. Send renaiss settings in DM again whenever you need to switch to another community you administer."
        }
      ]
    },
    operatorProbability: {
      eyebrow: "Community-scoped operations",
      title: "DM Probability and Card Settings",
      description: "Select one community first. Every command and button below changes only that selected community.",
      items: [
        {
          title: "Select the community scope",
          action: "/allowchat -> renaiss settings -> DM: renaiss settings -> choose community",
          detail: "Run /allowchat in the group as a Telegram administrator. Open the DM picker and choose the community before changing any value.",
          result: "The chosen community becomes the selected community for later DM commands and panel buttons."
        },
        {
          title: "Set Activity Credit Drop Chance",
          action: "renaiss credit chance 5",
          detail: "Enter a whole number from 0 to 100. This is the chance that an eligible community message awards a Renaiss Credit.",
          result: "The selected community's eligible message Credit Drop Chance becomes 5%."
        },
        {
          title: "Set all Card Drop Chances",
          action: "renaiss card chances 5 10 20 25 40",
          detail: "Enter values in active tier order. For a predictable complete distribution, provide one value per tier and make the total 100%.",
          result: "The selected community's Campaign Pack uses the new tier distribution."
        },
        {
          title: "Change one card tier",
          action: "Cards -> Tier 1 -> Edit Chance | renaiss card 1 chance 0.5",
          detail: "Use the DM buttons or the equivalent command. The entered value is the selected tier's percentage.",
          result: "The selected tier changes to 0.5% and the remaining tiers are rebalanced automatically."
        },
        {
          title: "Edit card name and stock",
          action: "Cards -> Tier -> Edit Card Name / Edit Total Stock / Add Stock / Remove Stock / Reset Stock",
          detail: "Use the tier editor for card metadata and inventory. The current DM panel does not upload or replace card artwork.",
          result: "The selected tier's name or stock changes without changing another community."
        },
        {
          title: "Set the Pack Booster bonus",
          action: "renaiss pack booster chance 5",
          detail: "Enter 0 to 100. This adds percentage points to Activity Credit Drop Chance; it does not change card drop chances.",
          result: "Collectors with an active Pack Booster receive a +5 percentage-point Credit chance bonus."
        },
        {
          title: "Set Pack Booster duration",
          action: "renaiss pack booster duration 7 days",
          detail: "Use a duration from 1 minute through 365 days.",
          result: "New standard Pack Boosters in the selected community use a seven-day duration."
        },
        {
          title: "Define which messages are eligible",
          action: "renaiss cooldown 30 | renaiss minimum length 3",
          detail: "Cooldown limits how often one collector can earn from messages. Minimum length rejects shorter messages before the Credit chance is evaluated.",
          result: "Only eligible messages proceed to the selected community's Credit probability check."
        },
        {
          title: "Verify or switch scope",
          action: "Refresh Settings | renaiss cards | DM: renaiss settings",
          detail: "Refresh the panel or review the card table after a change. Send renaiss settings in DM to open the picker again.",
          result: "You can verify the selected community or switch safely to another community you administer."
        }
      ]
    },
    operatorSafety: {
      eyebrow: "Safety",
      title: "Operator Safety",
      items: [
        {
          title: "Protect credentials and private data",
          detail: "Never expose the bot token, database or Supabase URL/password, or private chat and user data."
        },
        {
          title: "Keep wallets display-only",
          detail: "Use display-only wallet addresses only; never request or store private keys or signatures."
        },
        {
          title: "Use original card IP",
          detail: "Use only original card IP and assets; never use real TCG or third-party IP assets."
        },
        {
          title: "Treat the index as beta",
          detail: "Validate the limits of the beta Renaiss Index and never present it as a production value claim."
        }
      ]
    },
    operator: [
      {
        command: "renaiss credits 5 grant",
        title: "Grant Renaiss Credits",
        description: "Reply to a collector in the current community and grant five Renaiss Credits.",
        expected: "The target collector and remaining balance are confirmed.",
        replyRequired: true
      },
      {
        command: "renaiss credits 5 deduct",
        title: "Deduct Renaiss Credits",
        description: "Reply to a collector in the current community and deduct five Renaiss Credits when the balance permits.",
        expected: "The deduction or insufficient-balance result is confirmed.",
        replyRequired: true
      },
      {
        command: "renaiss credit chance 5",
        title: "Set Credit Drop Chance",
        description: "Set the activity Credit Drop Chance to 5% for the selected community.",
        expected: "The community title and new chance are confirmed."
      },
      {
        command: "renaiss card chances 5 10 20 25 40",
        title: "Set all Card Drop Chances",
        description: "Set all Campaign Pack Card Drop Chances in tier order for the selected community.",
        expected: "The community title and normalized tier chances are confirmed."
      },
      {
        command: "renaiss card 1 chance 0.5",
        title: "Set one Card Drop Chance",
        description: "Set one tier's Card Drop Chance without changing the selected community scope.",
        expected: "The community title, tier, and new chance are confirmed."
      },
      {
        command: "renaiss pack booster chance 5",
        title: "Set Pack Booster chance",
        description: "Set the Pack Booster activity bonus to five percentage points for the selected community.",
        expected: "The selected community's booster bonus is confirmed."
      },
      {
        command: "renaiss pack booster duration 7 days",
        title: "Set Pack Booster duration",
        description: "Set the standard Pack Booster duration to seven days for the selected community.",
        expected: "The selected community's duration is confirmed."
      },
      {
        command: "renaiss pack booster grant",
        title: "Grant a Pack Booster",
        description: "Grant the configured Pack Booster by replying in a community or appending the optional @username argument. In DM, @username is required.",
        expected: "The target collector, bonus, and expiry are confirmed."
      },
      {
        command: "renaiss campaign pack booster grant",
        title: "Grant a Campaign Pack Booster",
        description: "Grant a Pack Booster that expires at Campaign end by replying in a community or appending the optional @username argument. In DM, @username is required.",
        expected: "The target collector, bonus, and campaign-end expiry are confirmed."
      },
      {
        command: "renaiss settings",
        title: "Open operator settings",
        description: "In a group, this directs the operator to the bot's private chat (DM). In DM, it shows a picker of manageable communities.",
        expected: "After a community is selected, its operator controls and current settings are shown."
      },
      {
        command: "renaiss status",
        title: "Review runtime status",
        description: "Review aggregate bot and community runtime counters.",
        expected: "Aggregate status is shown without credentials."
      },
      {
        command: "renaiss cards",
        title: "Review card configuration",
        description: "Review configured card tiers, chances, stock, and the current Campaign label for the selected community.",
        expected: "The current per-community card configuration is shown."
      }
    ],
    galleryTitle: "Slab Card Gallery",
    galleryDescription: "Campaign Pack reveals and the Grouped Album Collection use the same fictional v3 Slab Card images.",
    copy: "Copy",
    copied: "Copied",
    copyFailed: "Copy failed",
    resultLabel: "Result",
    referenceLabel: "Reference",
    gradeLabel: "Grade",
    rarityLabel: "Rarity",
    rarityValues: {
      Common: "Common",
      Rare: "Rare",
      Epic: "Epic",
      Legendary: "Legendary",
      "Black Label": "Black Label"
    },
    imageUnavailableLabel: "Image unavailable",
    scopeTitle: "Scope and safety",
    scopeItems: [
      "Fictional off-chain cards only.",
      "No NFT minting or wallet signing.",
      "No physical card custody or marketplace listing.",
      "The Renaiss OS Index is beta reference data, not proof of value."
    ]
  },
  ko: {
    languageOptions: {
      en: "영어",
      ko: "한국어"
    },
    sectionNavLabel: "가이드 섹션",
    resultLabel: "결과",
    referenceLabel: "참고",
    gradeLabel: "등급",
    rarityLabel: "희귀도",
    rarityValues: {
      Common: "일반",
      Rare: "레어",
      Epic: "에픽",
      Legendary: "전설",
      "Black Label": "블랙 라벨"
    },
    imageUnavailableLabel: "이미지를 불러올 수 없음",
    brand: "Renaiss 컬렉터 가이드",
    openBot: "Renaiss Pack Bot 열기",
    languageLabel: "언어",
    tabs: {
      collector: "컬렉터",
      operator: "운영자"
    },
    quickStartTitle: "빠른 시작",
    quickStartSteps: [
      {
        title: "메인 메뉴 열기",
        detail: "수집하는 커뮤니티에서 renaiss를 보낸다."
      },
      {
        title: "Renaiss Credits 확인",
        detail: "Campaign Pack을 열기 전에 renaiss credits를 보낸다."
      },
      {
        title: "Campaign Pack 열기",
        detail: "renaiss open pack을 보내고 봉인된 슬롯을 선택한다."
      },
      {
        title: "컬렉션 확인",
        detail: "renaiss collection을 보내 Grouped Album Collection에서 고유 카드와 각 수량을 확인한다."
      }
    ],
    collector: [
      {
        command: "renaiss",
        title: "메인 메뉴 열기",
        description: "Credits, Open Pack, Ranking, Collection, Pack Boosters, Cards, Community Drops 또는 Help를 선택한다.",
        expected: "대화형 Renaiss 메뉴가 전송된다."
      },
      {
        command: "renaiss credits",
        title: "Renaiss Credits 확인",
        description: "Renaiss Credits는 현재 커뮤니티 안에서 사용자별로 기록된다.",
        expected: "현재 Renaiss Credits 잔액이 표시된다."
      },
      {
        command: "renaiss open pack",
        title: "Campaign Pack 열기",
        description: "성공한 Campaign Pack 오픈 한 번에 Renaiss Credit 한 개를 사용한다.",
        expected: "봉인된 슬롯 보드가 열리고, 리빌 프레임 뒤에 v3 Slab Card 이미지가 표시된다."
      },
      {
        command: "renaiss collection",
        title: "Grouped Album Collection 열기",
        description: "개인 Grouped Album Collection에서 보유한 고유 카드를 수량과 함께 한 번씩 표시한다.",
        expected: "요약과 스포일러가 적용되지 않은 단일 사진 또는 미디어 그룹 갤러리가 전송된다."
      },
      {
        command: "renaiss drops",
        title: "Community Drops 확인",
        description: "Community Drops는 커뮤니티 전체 카드 기록이며 개인 Grouped Album Collection과 별도다.",
        expected: "커뮤니티 드랍 기록과 기간 제어가 표시된다."
      },
      {
        command: "renaiss rank",
        title: "Campaign 랭킹 확인",
        description: "커뮤니티 컬렉터의 현재 Campaign 랭킹을 확인한다.",
        expected: "현재 캠페인 점수 기준으로 컬렉터 순위가 표시된다."
      },
      {
        command: "renaiss rank all",
        title: "전체 기간 랭킹 확인",
        description: "현재 커뮤니티 컬렉터의 전체 기간 랭킹을 확인한다.",
        expected: "커뮤니티의 전체 기간 점수 기준으로 컬렉터 순위가 표시된다."
      },
      {
        command: "renaiss boosters",
        title: "Pack Boosters 확인",
        description: "Pack Boosters는 활동 Renaiss Credit 확률에 영향을 주며 카드 소유권에는 영향을 주지 않는다.",
        expected: "활성 Pack Booster 보너스와 만료 시간이 표시된다."
      },
      {
        command: "renaiss wallet 0x1234567890abcdef1234567890abcdef12345678",
        title: "표시 전용 BNB Chain 지갑 연결",
        description: "표시 전용 BNB Chain 주소를 연결한다. 개인키, 서명, 민팅 또는 거래를 요청하지 않는다.",
        expected: "정규화된 주소가 표시 전용 컬렉터 정보로 저장된다."
      }
    ],
    operatorSetup: {
      eyebrow: "설정",
      title: "운영자 설정",
      items: [
        {
          title: "전용 봇 만들기",
          detail: "BotFather에서 전용 봇을 만들고 설정한다. 봇 토큰은 Git에서 제외된 로컬 환경 파일에만 보관하고, 이 가이드·채팅·저장소에 붙여 넣지 않는다."
        },
        {
          title: "프라이버시 모드 신중히 설정",
          detail: "그룹 활동 집계가 필요할 때만 BotFather 프라이버시 모드를 비활성화한다."
        },
        {
          title: "격리된 커뮤니티에서 시작",
          detail: "먼저 격리된 커뮤니티나 테스트 커뮤니티에 봇을 추가하고, 의도한 워크플로에 필요한 권한만 부여한다."
        },
        {
          title: "보호된 대시보드 사용",
          detail: "운영 대시보드는 비밀번호로 보호된 경로로만 연다. 비밀번호와 세션 시크릿은 로컬에서 설정하며 공개 가이드에 포함하지 않는다."
        }
      ]
    },
    operatorPanel: {
      eyebrow: "DM 제어",
      title: "DM 설정 패널",
      items: [
        {
          title: "커뮤니티 등록",
          detail: "Telegram 그룹 또는 커뮤니티 관리자가 해당 커뮤니티에서 /allowchat을 보낸다. 관리자가 자기 커뮤니티를 등록할 때 별도의 Renaiss 슈퍼어드민 승인은 필요하지 않다."
        },
        {
          title: "커뮤니티 선택기 열기",
          detail: "커뮤니티에서 renaiss settings를 보내 DM 안내를 받은 뒤, 봇 개인 채팅(DM)에서 renaiss settings를 보내고 자신이 관리하는 커뮤니티를 선택한다."
        },
        {
          title: "Cards",
          detail: "선택한 커뮤니티의 카드 티어, 드랍 확률, 남은 재고와 현재 팩 설정을 확인한다."
        },
        {
          title: "Ranking",
          detail: "선택한 커뮤니티의 현재 Campaign 랭킹 또는 전체 기간 컬렉터 랭킹을 연다."
        },
        {
          title: "Winners와 Collect Winners",
          detail: "Winners에서 당첨 기록을 확인하고, Collect Winners에서 설정된 당첨자 수집 및 정산 흐름을 실행한다."
        },
        {
          title: "Item Holders와 Item Log",
          detail: "Item Holders에서 Pack Booster 보유자를 확인하고, Item Log에서 아이템 지급, 사용, 만료 기록을 확인한다."
        },
        {
          title: "티어 제어",
          detail: "Add Tier와 Remove Tier로 티어 수를 변경하고, Quick Add Tier로 기본 설정이 적용된 다음 티어를 빠르게 만든다."
        },
        {
          title: "Card Setup Guide",
          detail: "각 티어의 카드 이름, 확률, 재고와 중복 당첨 규칙을 설정하는 정확한 텍스트 명령 예시를 연다."
        },
        {
          title: "도움말과 새로고침",
          detail: "Operator Help는 운영자 명령 안내를 열고, Refresh Settings는 선택한 커뮤니티의 최신 설정과 패널을 다시 불러온다."
        },
        {
          title: "적용 범위 확인",
          detail: "모든 패널 동작은 선택한 커뮤니티에만 적용된다. 다른 관리 커뮤니티로 전환하려면 DM에서 renaiss settings를 다시 보낸다."
        }
      ]
    },
    operatorProbability: {
      eyebrow: "커뮤니티별 운영",
      title: "DM 확률 및 카드 설정",
      description: "먼저 커뮤니티 하나를 선택한다. 아래 명령과 버튼은 모두 선택한 커뮤니티에만 적용된다.",
      items: [
        {
          title: "적용할 커뮤니티 선택",
          action: "/allowchat -> renaiss settings -> DM: renaiss settings -> 커뮤니티 선택",
          detail: "Telegram 관리자로 그룹에서 /allowchat을 실행한다. 값을 변경하기 전에 DM 선택기를 열고 관리할 커뮤니티를 선택한다.",
          result: "선택한 커뮤니티가 이후 DM 명령과 패널 버튼의 적용 대상으로 지정된다."
        },
        {
          title: "활동 Credit 드랍 확률 설정",
          action: "renaiss credit chance 5",
          detail: "0부터 100까지의 정수를 입력한다. 조건을 충족한 커뮤니티 메시지가 Renaiss Credit을 받는 확률이다.",
          result: "선택한 커뮤니티의 유효 메시지 Credit 드랍 확률이 5%가 된다."
        },
        {
          title: "전체 카드 드랍 확률 설정",
          action: "renaiss card chances 5 10 20 25 40",
          detail: "활성 티어 순서대로 값을 입력한다. 예측 가능한 전체 분포를 위해 티어마다 값을 하나씩 입력하고 합계를 100%로 맞춘다.",
          result: "선택한 커뮤니티의 Campaign Pack이 새로운 티어 분포를 사용한다."
        },
        {
          title: "카드 티어 하나의 확률 변경",
          action: "Cards -> Tier 1 -> Edit Chance | renaiss card 1 chance 0.5",
          detail: "DM 버튼이나 같은 기능의 명령어를 사용한다. 입력값은 선택한 티어의 백분율이다.",
          result: "선택한 티어가 0.5%로 변경되고 나머지 티어 확률은 자동으로 재분배된다."
        },
        {
          title: "카드 이름과 재고 편집",
          action: "Cards -> Tier -> Edit Card Name / Edit Total Stock / Add Stock / Remove Stock / Reset Stock",
          detail: "티어 편집기에서 카드 정보와 재고를 관리한다. 현재 DM 패널에서는 카드 이미지를 업로드하거나 교체하지 않는다.",
          result: "다른 커뮤니티에는 영향을 주지 않고 선택한 티어의 이름이나 재고가 변경된다."
        },
        {
          title: "Pack Booster 보너스 설정",
          action: "renaiss pack booster chance 5",
          detail: "0부터 100까지 입력한다. 활동 Credit 드랍 확률에 퍼센트포인트를 더하며 카드 드랍 확률은 바꾸지 않는다.",
          result: "활성 Pack Booster 보유자는 Credit 확률에 +5%p 보너스를 받는다."
        },
        {
          title: "Pack Booster 기간 설정",
          action: "renaiss pack booster duration 7 days",
          detail: "1분부터 365일까지의 기간을 사용한다.",
          result: "선택한 커뮤니티에서 새로 지급하는 기본 Pack Booster 기간이 7일이 된다."
        },
        {
          title: "확률 판정 대상 메시지 설정",
          action: "renaiss cooldown 30 | renaiss minimum length 3",
          detail: "Cooldown은 한 컬렉터가 메시지로 적립할 수 있는 간격을 제한한다. 최소 길이보다 짧은 메시지는 Credit 확률 판정 전에 제외된다.",
          result: "조건을 충족한 메시지만 선택한 커뮤니티의 Credit 확률 판정으로 넘어간다."
        },
        {
          title: "설정 확인 또는 커뮤니티 전환",
          action: "Refresh Settings | renaiss cards | DM: renaiss settings",
          detail: "변경 후 패널을 새로고침하거나 카드 표를 확인한다. DM에서 renaiss settings를 다시 보내면 선택기가 열린다.",
          result: "선택한 커뮤니티 설정을 확인하거나 자신이 관리하는 다른 커뮤니티로 안전하게 전환할 수 있다."
        }
      ]
    },
    operatorSafety: {
      eyebrow: "안전",
      title: "운영자 안전 수칙",
      items: [
        {
          title: "자격 증명과 개인정보 보호",
          detail: "봇 토큰, 데이터베이스 또는 Supabase URL·비밀번호, 비공개 채팅·사용자 데이터를 절대 노출하지 않는다."
        },
        {
          title: "지갑은 표시 전용",
          detail: "표시 전용 지갑 주소만 사용하고 개인키나 서명을 요청하거나 저장하지 않는다."
        },
        {
          title: "오리지널 카드 IP 사용",
          detail: "오리지널 카드 IP와 자산만 사용하며 실제 TCG나 제3자 IP 자산을 사용하지 않는다."
        },
        {
          title: "인덱스는 베타로 검증",
          detail: "베타 Renaiss Index의 한계를 검증하고 프로덕션 수준의 가치 주장으로 제시하지 않는다."
        }
      ]
    },
    operator: [
      {
        command: "renaiss credits 5 grant",
        title: "Renaiss Credits 지급",
        description: "현재 커뮤니티에서 컬렉터 메시지에 답장하여 Renaiss Credits 5개를 지급한다.",
        expected: "대상 컬렉터와 남은 잔액이 확인된다.",
        replyRequired: true
      },
      {
        command: "renaiss credits 5 deduct",
        title: "Renaiss Credits 차감",
        description: "현재 커뮤니티에서 컬렉터 메시지에 답장하여 잔액이 허용할 때 Renaiss Credits 5개를 차감한다.",
        expected: "차감 결과 또는 잔액 부족 결과가 확인된다.",
        replyRequired: true
      },
      {
        command: "renaiss credit chance 5",
        title: "Credit Drop Chance 설정",
        description: "선택한 커뮤니티의 활동 Credit Drop Chance를 5%로 설정한다.",
        expected: "커뮤니티 제목과 새 확률이 확인된다."
      },
      {
        command: "renaiss card chances 5 10 20 25 40",
        title: "모든 Card Drop Chances 설정",
        description: "선택한 커뮤니티의 Campaign Pack Card Drop Chances를 등급 순서대로 설정한다.",
        expected: "커뮤니티 제목과 정규화된 등급별 확률이 확인된다."
      },
      {
        command: "renaiss card 1 chance 0.5",
        title: "한 등급의 Card Drop Chance 설정",
        description: "선택한 커뮤니티 범위를 바꾸지 않고 특정 등급의 Card Drop Chance를 설정한다.",
        expected: "커뮤니티 제목, 등급, 새 확률이 확인된다."
      },
      {
        command: "renaiss pack booster chance 5",
        title: "Pack Booster 확률 설정",
        description: "선택한 커뮤니티의 Pack Booster 활동 보너스를 5%p로 설정한다.",
        expected: "선택한 커뮤니티의 부스터 보너스가 확인된다."
      },
      {
        command: "renaiss pack booster duration 7 days",
        title: "Pack Booster 기간 설정",
        description: "선택한 커뮤니티의 기본 Pack Booster 기간을 7일로 설정한다.",
        expected: "선택한 커뮤니티의 기간이 확인된다."
      },
      {
        command: "renaiss pack booster grant",
        title: "Pack Booster 지급",
        description: "커뮤니티에서는 컬렉터 메시지에 답장하거나 선택 사항인 @username 인수를 뒤에 붙여 설정된 Pack Booster를 지급한다. DM에서는 @username이 필수다.",
        expected: "대상 컬렉터, 보너스, 만료 시간이 확인된다."
      },
      {
        command: "renaiss campaign pack booster grant",
        title: "Campaign Pack Booster 지급",
        description: "커뮤니티에서는 컬렉터 메시지에 답장하거나 선택 사항인 @username 인수를 뒤에 붙여 Campaign 종료 시 만료되는 Pack Booster를 지급한다. DM에서는 @username이 필수다.",
        expected: "대상 컬렉터, 보너스, 캠페인 종료 시 만료가 확인된다."
      },
      {
        command: "renaiss settings",
        title: "운영자 설정 열기",
        description: "그룹에서는 운영자를 봇과의 개인 채팅(DM)으로 안내한다. DM에서는 관리할 수 있는 커뮤니티 선택 목록을 표시한다.",
        expected: "커뮤니티를 선택하면 해당 커뮤니티의 운영자 제어와 현재 설정이 표시된다."
      },
      {
        command: "renaiss status",
        title: "실행 상태 확인",
        description: "봇과 커뮤니티의 집계 실행 지표를 확인한다.",
        expected: "자격 증명 없이 집계 상태가 표시된다."
      },
      {
        command: "renaiss cards",
        title: "카드 설정 확인",
        description: "선택한 커뮤니티의 카드 등급, 확률, 재고, 현재 Campaign 라벨을 확인한다.",
        expected: "현재 커뮤니티별 카드 설정이 표시된다."
      }
    ],
    galleryTitle: "Slab Card 갤러리",
    galleryDescription: "Campaign Pack 리빌과 Grouped Album Collection은 같은 가상 v3 Slab Card 이미지를 사용한다.",
    copy: "복사",
    copied: "복사됨",
    copyFailed: "복사 실패",
    scopeTitle: "범위와 안전",
    scopeItems: [
      "가상의 오프체인 카드만 제공합니다.",
      "NFT 민팅이나 지갑 서명은 하지 않습니다.",
      "실물 카드 보관이나 마켓플레이스 등록은 제공하지 않습니다.",
      "Renaiss OS Index는 베타 참고 데이터이며 가치의 증거가 아닙니다."
    ]
  }
};
