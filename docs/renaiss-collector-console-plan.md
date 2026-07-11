# Renaiss Collector Console 기획안

## 한 줄 설명

Renaiss Collector Console은 텔레그램 커뮤니티 활동을 Renaiss Credits로 전환하고, 유저가 Campaign Pack을 열어 가상의 Renaiss Slab Card를 수집하게 해 주는 collector economy 운영 도구다.

## 목표

Renaiss Tech Hackathon S1의 Tool 트랙 제출용 프로젝트를 만든다. 이 프로젝트는 게임 자체보다 운영 도구에 가깝다. 봇은 커뮤니티 참여와 카드팩 오픈 인터페이스가 되고, 대시보드는 운영자와 심사위원이 참여 지표, 카드팩 오픈, 카드 드롭, 희귀도 분포, 랭킹, 지갑 연결 현황을 볼 수 있는 콘솔이 된다.

## 핵심 방향

우리는 슬랩카드로 간다.

슬랩카드는 감정된 실물 카드가 투명 케이스에 들어 있는 형태를 말한다. Renaiss 홈페이지의 감성은 실제 수집 카드, 감정 등급, 케이스, 마켓플레이스 쇼케이스에 있다. 우리는 그 느낌을 가져오되, 실제 포켓몬, 원피스, PSA, BGS 같은 IP와 로고는 사용하지 않는다.

우리 카드의 정체성은 다음과 같다.

- 실제 카드가 아닌 가상의 Campaign Card
- 온체인 민팅이 아닌 MVP용 off-chain collector record
- Renaiss 세계관에 맞춘 투명 슬랩 케이스
- 커뮤니티 활동으로 획득한 Credits를 사용해 여는 Campaign Pack
- BNB Chain wallet address는 display-only 연결

## 왜 Tool 트랙에 맞는가

Tool 트랙은 dashboards, bots, data tools, collector utilities, community operations helpers와 잘 맞는다. 이 프로젝트는 다음을 모두 가진다.

- Telegram bot: 유저 참여, 포인트 확인, 팩 오픈, 컬렉션 조회
- Dashboard: 운영 지표, 카드 드롭 현황, 유저 랭킹, 카드 분포
- Collector utility: 커뮤니티 활동을 수집 기록으로 바꾸는 도구
- Data tool: activity, credit, drop, rarity, wallet-linked record를 조회

## 사용자

### Collector

커뮤니티에 참여하고 Credits를 모은다. Credits로 Campaign Pack을 열고, 뽑힌 Slab Card를 컬렉션에서 확인한다. 선택적으로 BNB Chain wallet address를 연결해 collector record에 표시한다.

### Operator

캠페인을 운영하고 Credits를 지급하거나 차감한다. 카드 드롭 구성, 희귀도, 시즌 또는 캠페인 기간, 랭킹, 유저 활동을 확인한다.

### Judge

데모를 통해 community activity -> credits -> pack open -> slab card collection -> dashboard analytics 흐름을 빠르게 이해한다.

## MVP 기능

### Telegram Bot

- `renaiss` 또는 `/start`: 메뉴 열기
- `credits`: 내 Renaiss Credits 확인
- `open pack`: Credits를 사용해 Campaign Pack 열기
- `collection`: 내 Slab Card 컬렉션 조회
- `rank`: 캠페인 활동 랭킹 확인
- `wallet 0x...`: BNB Chain wallet address 표시용 연결
- 운영자 지급/차감: 특정 유저에게 Credits 지급 또는 차감

### Dashboard

- Active Communities
- Active Collectors
- Credits Issued
- Credits Spent
- Pack Opens
- Card Drops
- Rarity Distribution
- Top Collectors
- Campaign Performance
- Wallet Linked Collectors

## 도메인 변환표

| 기존 도메인 | Renaiss 도메인 |
| --- | --- |
| legacy community bot | Renaiss |
| legacy reward credit / ticket | Renaiss Credits |
| 뽑기 / draw | Open Pack |
| 상품 / prize | Campaign Card |
| 등수 / tier | Rarity |
| 당첨 기록 / draw history | Card Drop History |
| 인벤토리 | Collection |
| 시즌 | Campaign |
| legacy booster item 아이템 | Pack Booster |
| 방별 KPI 대시보드 | Collector Console |

## 카드 희귀도

- Common: Silver Slab
- Rare: Blue Slab
- Epic: Violet Slab
- Legendary: Gold Slab
- Black Label: Black and Gold Slab

## 예시 카드

- Genesis Signal #001
- Vault Prism #007
- Collector Flame #014
- Archive Key #021
- Origin Slab #099

## 안전 제약

이 프로젝트는 실제 카드 마켓플레이스가 아니다.

- 실제 포켓몬, 원피스, 기타 외부 IP 이미지 사용 금지
- 실제 카드 레이아웃 복제 금지
- PSA, BGS 등 실제 감정사 로고 사용 금지
- 실물 카드 보유, 보관, 감정, 판매를 주장하지 않음
- 실제 NFT 민팅을 MVP 기능으로 주장하지 않음
- BNB Chain wallet address는 표시/연결용만 제공
- `.env`, 토큰, DB URL, 로그, 운영 채팅방 정보, 개인 정보는 문서와 제출물에서 제외

## 데모 시나리오

1. 운영자가 Telegram 커뮤니티에 Renaiss Pack Bot을 추가한다.
2. 유저가 커뮤니티에서 활동한다.
3. 봇이 활동을 집계하고 Renaiss Credits를 지급한다.
4. 유저가 `open pack`으로 Campaign Pack을 연다.
5. 봇이 Slab Card 드롭 결과를 보여 준다.
6. 유저가 `collection`으로 보유 카드를 확인한다.
7. 운영자는 Dashboard에서 캠페인 성과와 카드 분포를 본다.

## 제출용 핵심 문장

Renaiss Collector Console is a community operations tool for collector campaigns. It turns Telegram community activity into Renaiss Credits, lets members open fictional Campaign Packs, records Renaiss Slab Card drops, and gives operators a dashboard for participation, pack opens, rarity distribution, rankings, and wallet-linked collector records.

## 구현 전략

기존 봇 구조를 버리지 않고 MVP에 필요한 표현과 흐름을 먼저 바꾼다. 내부 DB 테이블명은 초기 구현에서 유지할 수 있지만, 사용자에게 보이는 이름은 Renaiss Credits, Campaign Pack, Slab Card, Collection으로 바꾼다. 필요하면 이후 마이그레이션에서 내부 스키마를 더 깨끗한 카드 도메인으로 정리한다.
