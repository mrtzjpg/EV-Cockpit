export const DomStyles5Mixin = (Base) => class extends Base {
  _domStylesPart5() {
    return `<style>
          /* ===== EV WRAPPED HERO BANNER ===== */
          .wr-hero-banner {
            display: flex; align-items: center; justify-content: space-between; gap: 8px;
            margin-bottom: 10px; padding: 9px 12px; border-radius: 14px;
            background: color-mix(in srgb, var(--ev-accent) 16%, var(--ev-tile-bg));
            border: 1px solid color-mix(in srgb, var(--ev-accent) 45%, var(--ev-tile-border));
            color: var(--ev-text); font: inherit; font-size: 12px; font-weight: 700; box-sizing: border-box;
          }
          .wr-hero-banner-main {
            flex: 1; min-width: 0; display: flex; align-items: center; gap: 8px;
            border: none; background: transparent; color: inherit; font: inherit;
            cursor: pointer; text-align: left; padding: 0;
          }
          .wr-hero-banner-main ha-icon { --mdc-icon-size: 17px; color: var(--ev-accent-fg); flex-shrink: 0; }
          .wr-hero-banner-main span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
          .wr-hero-dismiss {
            width: 24px; height: 24px; border-radius: 999px; border: none;
            background: transparent; color: var(--ev-muted); cursor: pointer;
            display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; --mdc-icon-size: 15px;
          }

          /* ===== FULLSCREEN INSTAGRAM / SPOTIFY STORY DECK ===== */
          dialog#sheet-wrapped.wr-story-dialog {
            inset: 0; padding: 0; margin: 0; width: 100vw; max-width: 100vw; height: 100dvh; max-height: 100dvh;
            border: none; background: transparent; box-sizing: border-box;
          }
          dialog#sheet-wrapped.wr-story-dialog[open] {
            display: flex; align-items: center; justify-content: center; padding: 20px;
          }
          dialog#sheet-wrapped.wr-story-dialog::backdrop {
            background: rgba(4, 8, 12, 0.86); backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px);
          }

          .wr-story-shell {
            --wr-g1: #042f2e; --wr-g2: #065f46; --wr-orb1: #34e887; --wr-orb2: #10b981; --wr-pop: #34e887;
            position: relative; overflow: hidden;
            width: min(460px, 92vw); height: min(88dvh, 800px);
            display: flex; flex-direction: column;
            border-radius: 28px; padding: 14px 16px 16px; box-sizing: border-box;
            color: #ffffff;
            background: linear-gradient(155deg, var(--wr-g1) 0%, var(--wr-g2) 100%);
            box-shadow: 0 30px 90px rgba(0, 0, 0, 0.6);
            transition: background 0.45s ease;
          }

          /* 9 vibrant Spotify-Wrapped palettes */
          .wr-story-shell[data-wr-theme="emerald"]  { --wr-g1: #03221c; --wr-g2: #0b6e4f; --wr-orb1: #34e887; --wr-orb2: #0ea5e9; --wr-pop: #5ef2a0; }
          .wr-story-shell[data-wr-theme="violet"]   { --wr-g1: #1e103d; --wr-g2: #6d28d9; --wr-orb1: #ec4899; --wr-orb2: #8b5cf6; --wr-pop: #f472b6; }
          .wr-story-shell[data-wr-theme="ocean"]    { --wr-g1: #08203e; --wr-g2: #0e7490; --wr-orb1: #38bdf8; --wr-orb2: #22d3ee; --wr-pop: #7dd3fc; }
          .wr-story-shell[data-wr-theme="amber"]    { --wr-g1: #331607; --wr-g2: #b45309; --wr-orb1: #fbbf24; --wr-orb2: #f97316; --wr-pop: #fde047; }
          .wr-story-shell[data-wr-theme="cyan"]     { --wr-g1: #042430; --wr-g2: #0284c7; --wr-orb1: #2dd4bf; --wr-orb2: #38bdf8; --wr-pop: #5eead4; }
          .wr-story-shell[data-wr-theme="forest"]   { --wr-g1: #052e16; --wr-g2: #15803d; --wr-orb1: #86efac; --wr-orb2: #22c55e; --wr-pop: #bbf7d0; }
          .wr-story-shell[data-wr-theme="frost"]    { --wr-g1: #0f172a; --wr-g2: #1d4ed8; --wr-orb1: #60a5fa; --wr-orb2: #a5f3fc; --wr-pop: #93c5fd; }
          .wr-story-shell[data-wr-theme="indigo"]   { --wr-g1: #1e1b4b; --wr-g2: #4338ca; --wr-orb1: #818cf8; --wr-orb2: #34e887; --wr-pop: #a5b4fc; }
          .wr-story-shell[data-wr-theme="teal"]     { --wr-g1: #042f2e; --wr-g2: #0f766e; --wr-orb1: #2dd4bf; --wr-orb2: #34e887; --wr-pop: #5eead4; }
          .wr-story-shell[data-wr-theme="midnight"] { --wr-g1: #0b1116; --wr-g2: #1f2937; --wr-orb1: #34e887; --wr-orb2: #6366f1; --wr-pop: #5ef2a0; }

          .wr-bg-orb {
            position: absolute; border-radius: 50%; filter: blur(62px); opacity: 0.42; pointer-events: none; z-index: 0;
            animation: wrOrbFloat 9s ease-in-out infinite alternate;
          }
          .wr-bg-orb.orb-a { width: 260px; height: 260px; top: -80px; right: -70px; background: var(--wr-orb1); }
          .wr-bg-orb.orb-b { width: 240px; height: 240px; bottom: -70px; left: -80px; background: var(--wr-orb2); animation-delay: -4s; }

          .wr-story-hud, .wr-stage, .wr-nav { position: relative; z-index: 2; }
          .wr-story-hud { display: flex; flex-direction: column; gap: 10px; }
          .wr-progress { display: flex; gap: 4px; width: 100%; }
          .wr-prog-seg { flex: 1; height: 3.5px; border-radius: 999px; background: rgba(255, 255, 255, 0.28); overflow: hidden; }
          .wr-prog-seg.done { background: #ffffff; }
          .wr-prog-seg.active { background: #ffffff; box-shadow: 0 0 8px rgba(255, 255, 255, 0.65); }

          .wr-hud-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
          .wr-hud-brand { display: flex; align-items: center; gap: 8px; min-width: 0; }
          .wr-hud-badge {
            width: 30px; height: 30px; border-radius: 10px; flex-shrink: 0;
            display: inline-flex; align-items: center; justify-content: center;
            background: rgba(255, 255, 255, 0.18); color: #ffffff; --mdc-icon-size: 17px;
          }
          .wr-hud-meta { display: flex; flex-direction: column; min-width: 0; line-height: 1.15; }
          .wr-hud-title { font-size: 13px; font-weight: 800; color: #ffffff; }
          .wr-hud-sub { font-size: 10.5px; font-weight: 600; color: rgba(255, 255, 255, 0.72); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
          .wr-hud-actions { display: inline-flex; align-items: center; gap: 5px; flex-shrink: 0; }
          .wr-mode-toggle {
            display: inline-flex; padding: 2px; border-radius: 999px;
            background: rgba(255, 255, 255, 0.16); backdrop-filter: blur(8px);
          }
          .wr-mode-toggle .mini-pill {
            color: rgba(255, 255, 255, 0.8); padding: 4px 9px; font-size: 10.5px; font-weight: 700;
            border-radius: 999px; border: none; background: transparent; cursor: pointer;
          }
          .wr-mode-toggle .mini-pill.active { background: #ffffff; color: #0b1116; }
          .wr-period-sel {
            padding: 4px 6px; border-radius: 9px; border: 1px solid rgba(255, 255, 255, 0.25);
            background: rgba(0, 0, 0, 0.22); color: #ffffff; font: inherit; font-size: 11px; font-weight: 700;
          }
          .wr-period-sel option { color: #0d1210; background: #ffffff; }
          .wr-close-btn {
            width: 30px; height: 30px; border-radius: 999px; border: none;
            background: rgba(255, 255, 255, 0.16); color: #ffffff; cursor: pointer;
            display: inline-flex; align-items: center; justify-content: center; --mdc-icon-size: 17px;
          }
          .wr-close-btn:hover { background: rgba(255, 255, 255, 0.28); }

          .wr-stage {
            flex: 1; min-height: 0; display: flex; flex-direction: column;
            overflow-y: auto; padding: 14px 4px; cursor: pointer;
            scrollbar-width: none;
          }
          .wr-stage::-webkit-scrollbar { display: none; }
          #wr-slide-content { margin: auto 0; width: 100%; }
          .wr-slide { display: flex; flex-direction: column; gap: 13px; width: 100%; }
          .wr-slide.is-center { align-items: center; text-align: center; }
          .wr-slide-head { display: flex; align-items: center; gap: 10px; }

          .wr-slide-ico {
            width: 66px; height: 66px; border-radius: 22px;
            display: inline-flex; align-items: center; justify-content: center;
            background: rgba(255, 255, 255, 0.16); color: var(--wr-pop);
            border: 1px solid rgba(255, 255, 255, 0.24);
            --mdc-icon-size: 34px; box-shadow: 0 14px 30px rgba(0, 0, 0, 0.22);
          }
          .wr-slide-ico.sm { width: 42px; height: 42px; border-radius: 14px; --mdc-icon-size: 22px; }
          .wr-kicker {
            display: inline-flex; align-items: center; gap: 5px;
            font-size: 11px; font-weight: 800; letter-spacing: 0.10em; text-transform: uppercase;
            color: var(--wr-pop); --mdc-icon-size: 14px;
          }
          .wr-hero-num {
            font-size: clamp(36px, min(10.5vw, 7.2dvh), 54px); font-weight: 800; letter-spacing: -0.035em;
            line-height: 1.02; color: #ffffff; font-variant-numeric: tabular-nums;
            text-shadow: 0 6px 24px rgba(0, 0, 0, 0.28);
          }
          .wr-sub { font-size: 14px; font-weight: 500; color: rgba(255, 255, 255, 0.86); line-height: 1.4; }
          .wr-note {
            font-size: 12px; color: rgba(255, 255, 255, 0.9);
            background: rgba(0, 0, 0, 0.22); border: 1px solid rgba(255, 255, 255, 0.18);
            border-radius: 14px; padding: 10px 12px; line-height: 1.38;
          }
          .wr-pill {
            align-self: flex-start; display: inline-flex; align-items: center; gap: 6px;
            padding: 6px 13px; border-radius: 999px; font-size: 12px; font-weight: 800;
            background: var(--wr-pop); color: #09130f; --mdc-icon-size: 15px;
          }
          .wr-slide.is-center .wr-pill { align-self: center; }
          .wr-tap-hint { font-size: 11px; font-weight: 600; color: rgba(255, 255, 255, 0.56); letter-spacing: 0.04em; }

          .wr-pers-badge {
            width: 96px; height: 96px; border-radius: 30px;
            display: inline-flex; align-items: center; justify-content: center;
            background: #ffffff; color: #0d1210; --mdc-icon-size: 48px;
            box-shadow: 0 18px 46px rgba(0, 0, 0, 0.35);
          }
          .wr-pers-title { font-size: clamp(28px, 8vw, 36px); font-weight: 800; color: #ffffff; letter-spacing: -0.025em; }

          .wr-stat-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 9px; width: 100%; }
          .wr-stat {
            background: rgba(255, 255, 255, 0.13); border: 1px solid rgba(255, 255, 255, 0.18);
            backdrop-filter: blur(10px); border-radius: 16px; padding: 11px 13px; text-align: left;
          }
          .wr-stat.is-wide { grid-column: 1 / -1; }
          .wr-stat-lbl { display: inline-flex; align-items: center; gap: 5px; font-size: 11px; font-weight: 700; color: rgba(255, 255, 255, 0.78); --mdc-icon-size: 14px; }
          .wr-stat-val { font-size: 16px; font-weight: 800; color: #ffffff; margin-top: 4px; font-variant-numeric: tabular-nums; }

          .wr-quiz-card {
            width: 100%; box-sizing: border-box;
            background: rgba(0, 0, 0, 0.24); border: 1px solid rgba(255, 255, 255, 0.22);
            backdrop-filter: blur(12px); border-radius: 18px; padding: 14px;
            display: flex; flex-direction: column; gap: 9px; text-align: left;
          }
          .wr-quiz-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
          .wr-quiz-tag { display: inline-flex; align-items: center; gap: 4px; font-size: 10.5px; font-weight: 800; letter-spacing: 0.08em; text-transform: uppercase; color: var(--wr-pop); --mdc-icon-size: 14px; }
          .wr-quiz-skip { border: none; background: rgba(255, 255, 255, 0.14); color: #ffffff; font: inherit; font-size: 10.5px; font-weight: 700; padding: 3px 9px; border-radius: 999px; cursor: pointer; }
          .wr-quiz-q { font-size: 15px; font-weight: 800; color: #ffffff; line-height: 1.3; }
          .wr-quiz-opts { display: flex; flex-direction: column; gap: 7px; }
          .wr-quiz-btn {
            width: 100%; display: flex; align-items: center; gap: 8px;
            padding: 10px 12px; border-radius: 12px; border: 1px solid rgba(255, 255, 255, 0.24);
            background: rgba(255, 255, 255, 0.10); color: #ffffff;
            font: inherit; font-size: 13px; font-weight: 700; text-align: left; cursor: pointer; --mdc-icon-size: 17px;
          }
          .wr-quiz-btn:hover:not(:disabled) { background: rgba(255, 255, 255, 0.20); }
          .wr-quiz-btn.is-correct { background: var(--wr-pop); color: #09130f; border-color: var(--wr-pop); animation: wrQuizPop 0.35s ease; }
          .wr-quiz-btn.is-wrong { background: rgba(239, 68, 68, 0.30); color: #fecaca; border-color: rgba(248, 113, 113, 0.65); }
          .wr-quiz-fb { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; font-weight: 700; color: rgba(255, 255, 255, 0.88); --mdc-icon-size: 16px; }
          .wr-quiz-fb.is-ok { color: var(--wr-pop); }

          .wr-bars-12 {
            display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 5px; height: 112px;
            align-items: end; padding: 10px 8px; border-radius: 16px;
            background: rgba(0, 0, 0, 0.22); border: 1px solid rgba(255, 255, 255, 0.18);
          }
          .wr-bar-col { display: flex; flex-direction: column; align-items: center; justify-content: flex-end; gap: 4px; height: 100%; }
          .wr-bar {
            width: 100%; height: var(--h, 10%); border-radius: 5px;
            background: rgba(255, 255, 255, 0.34); transform-origin: bottom;
            animation: wrBarGrow 0.48s cubic-bezier(0.22, 1, 0.36, 1) both;
            animation-delay: calc(var(--i, 0) * 32ms);
          }
          .wr-bar.is-best { background: var(--wr-pop); box-shadow: 0 0 12px var(--wr-pop); }
          .wr-bar-col span { font-size: 9px; font-weight: 700; color: rgba(255, 255, 255, 0.75); }
          .wr-road-row { display: flex; justify-content: space-between; gap: 6px; font-size: 12px; color: rgba(255, 255, 255, 0.82); flex-wrap: wrap; }
          .wr-road-row b { color: #ffffff; }

          .wr-bench-list, .wr-dest-list { display: flex; flex-direction: column; gap: 7px; width: 100%; }
          .wr-bench-row, .wr-dest-item {
            display: flex; align-items: center; justify-content: space-between; gap: 8px;
            padding: 10px 12px; border-radius: 13px;
            background: rgba(255, 255, 255, 0.13); border: 1px solid rgba(255, 255, 255, 0.18);
            font-size: 12.5px; color: #ffffff;
          }
          .wr-bench-row b, .wr-dest-item b { color: var(--wr-pop); font-variant-numeric: tabular-nums; }

          .wr-share-layout { display: flex; flex-direction: column; align-items: center; gap: 11px; width: 100%; }
          .wr-share-side { display: flex; flex-direction: column; align-items: center; gap: 10px; width: 100%; }
          .wr-share-preview { display: flex; justify-content: center; width: 100%; }
          .wr-share-preview canvas { max-height: 44vh; max-width: 100%; width: auto; height: auto; border-radius: 18px; border: 1px solid rgba(255, 255, 255, 0.24); box-shadow: 0 16px 40px rgba(0, 0, 0, 0.42); }
          .wr-share-controls { display: flex; align-items: center; justify-content: center; gap: 10px; flex-wrap: wrap; }
          .wr-swatches { display: inline-flex; align-items: center; gap: 6px; padding: 3px 6px; border-radius: 999px; background: rgba(255, 255, 255, 0.14); }
          .wr-swatch { width: 20px; height: 20px; border-radius: 50%; border: 2px solid transparent; padding: 0; cursor: pointer; }
          .wr-swatch.active { border-color: #ffffff; box-shadow: 0 0 0 2px rgba(0, 0, 0, 0.35); }
          .wr-share-btns { display: flex; align-items: center; justify-content: center; gap: 8px; flex-wrap: wrap; }
          .wr-priv-row { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; font-weight: 600; color: rgba(255, 255, 255, 0.85); cursor: pointer; }

          .wr-nav { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding-top: 8px; }
          .wr-nav-btn {
            display: inline-flex; align-items: center; gap: 4px;
            padding: 9px 14px; border-radius: 999px; border: 1px solid rgba(255, 255, 255, 0.24);
            background: rgba(255, 255, 255, 0.14); color: #ffffff;
            font: inherit; font-size: 12.5px; font-weight: 800; cursor: pointer; --mdc-icon-size: 17px;
          }
          .wr-nav-btn.is-primary { background: #ffffff; color: #0b1116; border-color: #ffffff; }
          .wr-nav-btn:disabled { opacity: 0.35; cursor: default; }
          .wr-counter { font-size: 12px; font-weight: 800; color: rgba(255, 255, 255, 0.78); font-variant-numeric: tabular-nums; }
          .wr-empty { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px; min-height: 240px; color: rgba(255, 255, 255, 0.82); font-size: 13.5px; font-weight: 700; --mdc-icon-size: 32px; }

          /* Choreographed Spotify-style slide animations (scoped strictly to #sheet-wrapped!) */
          .wr-anim {
            animation: wrSlideIn 0.44s cubic-bezier(0.22, 1, 0.36, 1) both;
            animation-delay: calc(var(--d, 0) * 68ms);
          }
          @keyframes wrSlideIn {
            from { opacity: 0; transform: translateY(18px) scale(0.97); }
            to   { opacity: 1; transform: translateY(0) scale(1); }
          }
          @keyframes wrOrbFloat {
            from { transform: translate(0, 0) scale(1); }
            to   { transform: translate(-24px, 28px) scale(1.14); }
          }
          @keyframes wrBarGrow {
            from { transform: scaleY(0.05); opacity: 0.3; }
            to   { transform: scaleY(1); opacity: 1; }
          }
          @keyframes wrQuizPop {
            0% { transform: scale(1); }
            45% { transform: scale(1.035); }
            100% { transform: scale(1); }
          }
          @media (min-width: 641px) and (orientation: landscape) and (max-height: 860px) {
            .wr-story-shell { width: min(680px, 90vw); height: min(92dvh, 660px); border-radius: 26px; padding: 12px 20px 14px; }
            .wr-story-hud { gap: 7px; }
            .wr-stage { padding: 8px 4px; }
            .wr-slide { gap: 9px; }
            .wr-slide-ico { width: 52px; height: 52px; border-radius: 17px; --mdc-icon-size: 27px; }
            .wr-pers-badge { width: 72px; height: 72px; border-radius: 22px; --mdc-icon-size: 36px; }
            .wr-hero-num { font-size: clamp(32px, 6.4dvh, 48px); }
            .wr-pers-title { font-size: clamp(24px, 4.5dvh, 32px); }
            .wr-bars-12 { height: 90px; padding: 8px; }
            .wr-stat { padding: 9px 11px; }
            .wr-bench-row, .wr-dest-item { padding: 8px 11px; }
            .wr-quiz-card { padding: 11px 13px; gap: 7px; }
            .wr-quiz-btn { padding: 8px 11px; }
            .wr-share-layout { flex-direction: row; align-items: center; justify-content: center; gap: 22px; }
            .wr-share-preview { width: auto; flex: 0 0 auto; }
            .wr-share-preview canvas { max-height: min(58dvh, 410px); max-width: 42vw; }
            .wr-share-side { align-items: flex-start; text-align: left; width: auto; flex: 1; min-width: 210px; max-width: 280px; gap: 12px; }
            .wr-share-controls { flex-direction: column; align-items: flex-start; gap: 10px; }
            .wr-share-btns { justify-content: flex-start; }
          }
          @media (max-width: 640px), (max-height: 500px) {
            dialog#sheet-wrapped.wr-story-dialog[open] { padding: 0; align-items: stretch; justify-content: stretch; }
            .wr-story-shell {
              width: 100vw; max-width: 100vw; height: 100dvh; max-height: 100dvh;
              border-radius: 0;
              padding: calc(10px + env(safe-area-inset-top)) calc(14px + env(safe-area-inset-right)) calc(14px + env(safe-area-inset-bottom)) calc(14px + env(safe-area-inset-left));
            }
          }
          @media (prefers-reduced-motion: reduce) {
            .wr-anim, .wr-bg-orb, .wr-bar, .wr-quiz-btn.is-correct { animation: none !important; }
          }

          /* ===== WHAT'S NEW BANNER & POPUP (ALL USERS, THEME-AWARE) ===== */
          .wr-hero-banner.is-wn {
            background: var(--ev-tile-bg);
            border-color: var(--ev-tile-border);
          }
          .wn-list { display: flex; flex-direction: column; gap: 9px; }
          .wn-item {
            display: flex; align-items: flex-start; gap: 11px;
            padding: 11px 12px; border-radius: 15px;
            background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border);
          }
          .wn-ico {
            width: 34px; height: 34px; border-radius: 11px; flex-shrink: 0;
            display: inline-flex; align-items: center; justify-content: center;
            background: color-mix(in srgb, var(--ev-accent) 16%, transparent);
            color: var(--ev-accent-fg); --mdc-icon-size: 18px;
          }
          .wn-item-body { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
          .wn-item-title { font-size: 13px; font-weight: 700; color: var(--ev-text); line-height: 1.25; }
          .wn-item-desc { font-size: 12px; color: var(--ev-muted); line-height: 1.38; }
          .wn-actions { display: flex; flex-wrap: wrap; gap: 7px; }
          .wn-act-btn {
            display: inline-flex; align-items: center; gap: 6px;
            padding: 8px 12px; border-radius: 999px;
            border: 1px solid var(--ev-tile-border); background: var(--ev-tile-bg);
            color: var(--ev-text); font: inherit; font-size: 12px; font-weight: 700;
            cursor: pointer; --mdc-icon-size: 16px;
          }
          .wn-act-btn ha-icon { color: var(--ev-accent-fg); }
          .wn-footer {
            display: flex; align-items: center; justify-content: space-between; gap: 10px;
            padding-top: 4px; border-top: 1px solid var(--ev-tile-border);
          }
          .wn-gh-link {
            display: inline-flex; align-items: center; gap: 5px;
            font-size: 12px; font-weight: 600; color: var(--ev-muted);
            text-decoration: none; --mdc-icon-size: 14px;
          }
          .wn-gh-link:hover { color: var(--ev-text); }
          .wn-ok-btn {
            padding: 8px 18px; border-radius: 999px; border: none;
            background: var(--ev-accent); color: var(--ev-accent-text, #0d1210);
            font: inherit; font-size: 12.5px; font-weight: 800; cursor: pointer;
          }

          /* ===== HEADER VEHICLE STATUS ICON & TOP-DOWN EV DIAGRAM (ISSUE #7) ===== */
          .hero-status-rail {
            display: inline-flex; align-items: center; flex-shrink: 0;
          }
          .tile-slot[data-tile="hero"][data-size="2x1"] .hero-status-rail { display: none !important; }
          .hsr-car-btn {
            position: relative; height: 30px; min-width: 34px; padding: 0 7px; gap: 6px;
            border-radius: 999px; border: 1px solid var(--ev-tile-border); background: var(--ev-tile-bg);
            margin: 0; cursor: pointer; flex-shrink: 0;
            display: inline-flex; align-items: center; justify-content: center;
            box-sizing: border-box;
            transition: background 0.18s ease, border-color 0.18s ease, box-shadow 0.18s ease;
          }
          .hsr-car-rot {
            width: 26px; height: 15px; flex-shrink: 0;
            display: inline-flex; align-items: center; justify-content: center;
          }
          .hsr-car-rot .td-car-svg { transform: rotate(90deg); display: block; }
          .hsr-sep { width: 1px; height: 14px; background: var(--ev-tile-border); flex-shrink: 0; }
          .hsr-lock-ico {
            --mdc-icon-size: 14px; width: 14px; height: 14px;
            color: var(--ev-accent-fg); display: flex; align-items: center; justify-content: center;
            flex-shrink: 0;
          }
          .hsr-lock-ico.is-unlocked { color: #f59e0b; }
          .hsr-car-btn:hover { background: var(--ev-tile-hover); }
          .hsr-car-btn.is-ok {
            border-color: color-mix(in srgb, var(--ev-accent) 26%, var(--ev-tile-border));
          }
          .hsr-car-btn.is-warn {
            border-color: rgba(245, 158, 11, 0.55);
            background: rgba(245, 158, 11, 0.16);
            box-shadow: 0 0 10px rgba(245, 158, 11, 0.22);
          }
          .hsr-car-btn.is-alert {
            border-color: rgba(239, 68, 68, 0.62);
            background: rgba(239, 68, 68, 0.18);
            box-shadow: 0 0 12px rgba(239, 68, 68, 0.28);
          }
          .td-car-svg .td-body {
            fill: color-mix(in srgb, var(--ev-text) 82%, transparent);
            stroke: color-mix(in srgb, var(--ev-text) 25%, transparent); stroke-width: 1.2;
          }
          .td-car-svg .td-mirror { fill: color-mix(in srgb, var(--ev-text) 82%, transparent); }
          .td-car-svg .td-glass { fill: var(--ev-card-bg, #f8fafc); opacity: 0.92; }
          .td-car-svg .td-light { fill: var(--ev-card-bg, #ffffff); opacity: 0.72; }
          .td-car-svg .td-win { fill: var(--ev-card-bg, #f8fafc); opacity: 0.85; stroke: transparent; stroke-width: 0.9; }
          .td-car-svg .td-zone { fill: transparent; stroke: transparent; stroke-width: 1.3; }
          .td-car-svg .td-wheel { fill: color-mix(in srgb, var(--ev-muted) 55%, transparent); opacity: 0; }
          .td-car-svg.is-popup .td-wheel { opacity: 0.28; }
          .td-car-svg .td-wheel.is-alert { fill: #ef4444; opacity: 1; }
          .td-car-svg.is-warn .td-body { stroke: #f59e0b; stroke-width: 2; }
          .td-car-svg.is-alert .td-body { stroke: #ef4444; stroke-width: 2; }
          .td-car-svg .td-win.is-open { fill: #f59e0b; opacity: 1; stroke: #f59e0b; }
          .td-car-svg .td-win.is-open.is-rain { fill: #ef4444; opacity: 1; stroke: #ef4444; }
          .td-car-svg .td-zone.is-open { fill: rgba(245, 158, 11, 0.55); stroke: #f59e0b; }
          .td-car-svg .td-zone.is-open.is-rain { fill: rgba(239, 68, 68, 0.58); stroke: #ef4444; }
          .td-car-svg .td-door-wing { fill: none; stroke: #f59e0b; stroke-width: 3; stroke-linecap: round; }
          .td-car-svg .td-door-arc { fill: none; stroke: #f59e0b; stroke-width: 2; stroke-linecap: round; stroke-dasharray: 4 3; opacity: 0.92; }
          .hsr-cnt {
            position: absolute; top: -4px; right: -4px; min-width: 14px; height: 14px; padding: 0 3px;
            border-radius: 999px; background: #ef4444; color: #ffffff;
            font-size: 9px; font-weight: 800; line-height: 1;
            display: inline-flex; align-items: center; justify-content: center;
          }
          .hsr-cnt.is-warn { background: #f59e0b; color: #0d1210; }
          .vs-popup-body { display: flex; flex-direction: column; gap: 10px; }
          .vs-hero-preview { display: flex; justify-content: center; padding: 6px 0; }
          .vs-rain-banner {
            display: flex; align-items: center; gap: 8px; padding: 9px 12px; border-radius: 12px;
            background: rgba(239, 68, 68, 0.16); border: 1px solid rgba(239, 68, 68, 0.45);
            color: #ef4444; font-size: 12px; font-weight: 700; --mdc-icon-size: 18px;
          }
          .vs-all-ok {
            display: flex; align-items: center; justify-content: center; gap: 6px;
            font-size: 12px; font-weight: 700; color: #22c55e; --mdc-icon-size: 16px;
          }
          .vs-sec-lbl { font-size: 10.5px; font-weight: 800; letter-spacing: 0.06em; text-transform: uppercase; color: var(--ev-muted); }
          .vs-list { display: flex; flex-direction: column; gap: 6px; }
          .vs-row {
            width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 8px;
            padding: 9px 11px; border-radius: 12px; text-align: left; font: inherit;
            background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border); cursor: pointer;
          }
          .vs-row-l { display: flex; align-items: center; gap: 8px; min-width: 0; }
          .vs-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--ev-muted); flex-shrink: 0; }
          .vs-row.is-ok .vs-dot { background: #22c55e; }
          .vs-row.is-warn .vs-dot { background: #f59e0b; }
          .vs-row.is-alert .vs-dot { background: #ef4444; }
          .vs-row-txt { display: flex; flex-direction: column; min-width: 0; }
          .vs-row-name { font-size: 12.5px; font-weight: 700; color: var(--ev-text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
          .vs-row-det { font-size: 11px; color: var(--ev-muted); }
          .vs-row-val { font-size: 11.5px; font-weight: 800; color: var(--ev-muted); flex-shrink: 0; }
          .vs-row.is-ok .vs-row-val { color: #22c55e; }
          .vs-row.is-warn .vs-row-val { color: #f59e0b; }
          .vs-row.is-alert .vs-row-val { color: #ef4444; }
          .vs-lock-push {
            width: 100%; height: 44px; border-radius: 999px; border: none;
            background: var(--ev-accent); color: var(--ev-accent-text, #0d1210);
            font: inherit; font-size: 13px; font-weight: 800; cursor: pointer;
            display: inline-flex; align-items: center; justify-content: center; gap: 7px;
            --mdc-icon-size: 18px;
          }
          .vs-lock-push:disabled { opacity: 0.65; cursor: default; }
          .vs-slide-track {
            position: relative; width: 100%; height: 46px; border-radius: 999px;
            background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border);
            overflow: hidden; touch-action: none; user-select: none; -webkit-user-select: none;
            display: flex; align-items: center; justify-content: center; box-sizing: border-box;
          }
          .vs-slide-fill {
            position: absolute; left: 0; top: 0; bottom: 0; width: 0;
            background: rgba(245, 158, 11, 0.24); pointer-events: none;
            transition: width 0.2s ease;
          }
          .vs-slide-track.is-dragging .vs-slide-fill,
          .vs-slide-track.is-dragging .vs-slide-thumb { transition: none; }
          .vs-slide-lbl {
            position: relative; z-index: 1; font-size: 12.5px; font-weight: 700;
            color: var(--ev-muted); pointer-events: none; padding-left: 28px;
          }
          .vs-slide-track.is-done .vs-slide-lbl { color: #f59e0b; padding-left: 0; }
          .vs-slide-thumb {
            position: absolute; left: 4px; top: 4px; width: 38px; height: 38px;
            border-radius: 50%; z-index: 2; cursor: grab;
            background: #f59e0b; color: #0d1210;
            display: inline-flex; align-items: center; justify-content: center;
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.22); --mdc-icon-size: 18px;
            transition: transform 0.2s ease;
          }
          .vs-slide-thumb:active { cursor: grabbing; }

          /* ===== CLOUD CHARGE LIMIT SYNC BAR (ISSUE #6) ===== */
          .cl-sync-bar {
            display: flex; align-items: center; justify-content: space-between; gap: 8px;
            margin-top: 8px; padding: 8px 11px; border-radius: 12px; font-size: 12px; font-weight: 700;
            background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border); color: var(--ev-text);
          }
          .cl-sync-bar.is-pending, .cl-sync-bar.is-retrying { border-color: rgba(245, 158, 11, 0.45); background: rgba(245, 158, 11, 0.12); color: #f59e0b; }
          .cl-sync-bar.is-confirmed { border-color: rgba(34, 197, 94, 0.45); background: rgba(34, 197, 94, 0.12); color: #22c55e; }
          .cl-sync-bar.is-timeout { border-color: rgba(239, 68, 68, 0.45); background: rgba(239, 68, 68, 0.12); color: #ef4444; }
          .cl-sync-txt { display: inline-flex; align-items: center; gap: 6px; --mdc-icon-size: 15px; }
          .cl-sync-btns { display: inline-flex; align-items: center; gap: 5px; }
          .cl-sync-btn {
            padding: 4px 9px; border-radius: 999px; border: 1px solid currentColor;
            background: transparent; color: inherit; font: inherit; font-size: 11px; font-weight: 800;
            cursor: pointer; display: inline-flex; align-items: center; --mdc-icon-size: 14px;
          }
          .cl-sync-bar.is-pending .cl-sync-btn.is-go { background: #f59e0b; border-color: #f59e0b; color: #0d1210; }
          .cl-sync-bar.is-timeout .cl-sync-btn.is-go { background: #ef4444; border-color: #ef4444; color: #ffffff; }

          /* ===== SETTINGS DIAGNOSTICS EXPORT ===== */
          .set-diag-box {
            margin-top: 10px; padding: 11px 12px; border-radius: 14px;
            background: var(--ev-tile-bg); border: 1px solid var(--ev-tile-border);
            display: flex; flex-direction: column; gap: 7px;
          }
          .set-diag-head {
            display: inline-flex; align-items: center; gap: 7px;
            font-size: 12.5px; font-weight: 700; color: var(--ev-text); --mdc-icon-size: 16px;
          }
          .set-diag-actions {
            display: grid; grid-template-columns: 1.35fr 1fr; gap: 7px;
          }
          .set-diag-actions .set-ha-link { width: 100%; justify-content: center; }

          /* ===== INSIGHTS: SINCE CHARGE, TEMP CURVE, HYGIENE & RECURRING ROUTES ===== */
          .ins-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
          .ins-title { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; font-weight: 800; color: var(--ev-text); --mdc-icon-size: 16px; }
          .ins-badge { font-size: 10.5px; font-weight: 700; padding: 3px 8px; border-radius: 999px; background: var(--ev-bg); border: 1px solid var(--ev-tile-border); color: var(--ev-muted); white-space: nowrap; }
          .ins-badge.is-ok { background: color-mix(in srgb, #22c55e 14%, var(--ev-bg)); border-color: color-mix(in srgb, #22c55e 38%, transparent); color: #22c55e; }
          .ins-badge.is-warn { background: color-mix(in srgb, #f59e0b 14%, var(--ev-bg)); border-color: color-mix(in srgb, #f59e0b 38%, transparent); color: #f59e0b; }
          .ins-kpis { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; margin-top: 8px; }
          .ins-kpis-2x2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 6px; margin-top: 8px; }
          .ins-kpi { display: flex; flex-direction: column; gap: 1px; padding: 7px 9px; border-radius: 10px; background: var(--ev-bg); border: 1px solid var(--ev-tile-border); min-width: 0; }
          .ins-kpi b { font-size: 13.5px; font-weight: 800; color: var(--ev-text); font-variant-numeric: tabular-nums; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .ins-kpi b small { font-size: 10px; font-weight: 600; color: var(--ev-muted); }
          .ins-kpi span { font-size: 10.5px; color: var(--ev-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
          .ins-kpi span.is-better { color: #22c55e; font-weight: 700; }
          .ins-kpi span.is-worse { color: #f59e0b; font-weight: 700; }
          .ins-cyc-hist { margin-top: 9px; padding-top: 8px; border-top: 1px dashed var(--ev-tile-border); }
          .ins-cyc-hist-sum { list-style: none; cursor: pointer; display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 11px; font-weight: 700; color: var(--ev-text); }
          .ins-cyc-hist-sum::-webkit-details-marker { display: none; }
          .ins-cyc-hist-l { display: inline-flex; align-items: center; gap: 5px; --mdc-icon-size: 15px; min-width: 0; }
          .ins-cyc-hist-l span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
          .ins-cyc-hist-r { display: inline-flex; align-items: center; gap: 4px; font-size: 10.5px; font-weight: 600; color: var(--ev-muted); font-variant-numeric: tabular-nums; flex-shrink: 0; --mdc-icon-size: 15px; }
          .ins-cyc-hist .ins-chev { transition: transform 0.18s ease; }
          .ins-cyc-hist[open] .ins-chev { transform: rotate(180deg); }
          .ins-cyc-list { display: flex; flex-direction: column; gap: 8px; margin-top: 8px; }
          .ins-cyc-row { display: flex; flex-direction: column; gap: 3px; font-variant-numeric: tabular-nums; }
          .ins-cyc-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 11.5px; }
          .ins-cyc-soc { margin-left: 6px; font-size: 10px; font-weight: 600; color: var(--ev-muted); }
          .ins-cyc-meta { display: flex; align-items: center; justify-content: space-between; gap: 6px; font-size: 10.5px; color: var(--ev-muted); }
          .ins-bars { display: flex; flex-direction: column; gap: 6px; margin-top: 8px; }
          .ins-bar-row { display: grid; grid-template-columns: 72px 1fr 56px 76px; align-items: center; gap: 6px; font-size: 11px; font-variant-numeric: tabular-nums; }
          .ins-bar-row.is-cur .ins-bar-lbl { color: var(--ev-accent-fg); font-weight: 800; }
          .ins-bar-lbl { font-weight: 600; color: var(--ev-muted); white-space: nowrap; }
          .ins-bar-track { height: 8px; border-radius: 999px; background: var(--ev-track, rgba(148,163,184,0.22)); overflow: hidden; }
          .ins-bar-fill { height: 100%; border-radius: 999px; background: var(--ev-accent); }
          .ins-bar-fill.is-est { opacity: 0.45; }
          .ins-bar-val { font-weight: 800; color: var(--ev-text); text-align: right; white-space: nowrap; }
          .ins-bar-sub { font-size: 10px; color: var(--ev-muted); text-align: right; white-space: nowrap; }
          .ins-foot { display: flex; align-items: center; justify-content: space-between; margin-top: 7px; font-size: 10.5px; font-weight: 600; color: var(--ev-muted); }
          .bat-temp-range { margin-top: 10px; padding-top: 10px; border-top: 1px dashed var(--ev-tile-border); }
          .ins-hyg-bar { display: flex; height: 10px; border-radius: 999px; overflow: hidden; gap: 2px; margin-top: 8px; background: var(--ev-track, rgba(148,163,184,0.18)); }
          .ins-hyg-bar .seg-low { background: #ef4444; }
          .ins-hyg-bar .seg-opt { background: #22c55e; }
          .ins-hyg-bar .seg-high { background: #f59e0b; }
          .ins-hyg-bar .seg-vhigh { background: #f97316; }
          .ins-hyg-leg { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 7px; font-size: 10.5px; color: var(--ev-muted); }
          .ins-hyg-leg span { display: inline-flex; align-items: center; gap: 4px; }
          .ins-hyg-leg i { display: inline-block; width: 7px; height: 7px; border-radius: 50%; }
          .ins-hyg-leg .dot-low { background: #ef4444; }
          .ins-hyg-leg .dot-opt { background: #22c55e; }
          .ins-hyg-leg .dot-high { background: #f59e0b; }
          .ins-hyg-leg .dot-vhigh { background: #f97316; }
          .ins-after-chip { display: inline-flex; align-items: center; margin-top: 3px; font-size: 10.5px; font-weight: 700; padding: 2px 7px; border-radius: 999px; background: color-mix(in srgb, var(--ev-accent) 12%, var(--ev-bg)); color: var(--ev-accent-fg); border: 1px solid color-mix(in srgb, var(--ev-accent) 26%, transparent); }
          .ins-rec-summary { list-style: none; cursor: pointer; display: flex; align-items: center; justify-content: space-between; gap: 8px; }
          .ins-rec-summary::-webkit-details-marker { display: none; }
          .ins-route-list { display: flex; flex-direction: column; gap: 6px; margin-top: 8px; }
          .ins-route-row { padding: 7px 9px; border-radius: 10px; background: var(--ev-bg); border: 1px solid var(--ev-tile-border); }
          .ins-route-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 12px; }
          .ins-route-lbl { font-weight: 700; color: var(--ev-text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
          .ins-route-sub { display: flex; align-items: center; justify-content: space-between; gap: 6px; margin-top: 3px; font-size: 10.5px; color: var(--ev-muted); flex-wrap: wrap; }
</style>`;
  }
};
