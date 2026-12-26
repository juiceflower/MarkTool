<template>
  <div class="auth-canvas">
    <div class="auth-shell">
      <aside class="auth-showcase" aria-hidden="true">
        <div class="showcase-grid"></div>
        <div class="showcase-glow showcase-glow--top"></div>
        <div class="showcase-glow showcase-glow--bottom"></div>

        <div class="showcase-top">
          <div class="showcase-brand">
            <span class="showcase-brand-icon">
              <v-icon size="20" color="white">mdi-vector-square</v-icon>
            </span>
            <div>
              <div class="showcase-brand-name">MarkTool</div>
              <div class="showcase-brand-sub">Visual Annotation &amp; QA Studio</div>
            </div>
          </div>

          <h2 class="showcase-headline">图像美学标注与<br />质量评估工作台</h2>
          <p class="showcase-desc">
            面向图像评分、成对偏好对比与多人一致性复标的一体化协同标注平台。
          </p>
        </div>

        <div class="showcase-preview">
          <div class="preview-card preview-card--rating">
            <div class="preview-card-head">
              <span class="preview-tag">单图多维评分</span>
              <span class="preview-score">4.5 / 5.0</span>
            </div>
            <div class="preview-bars">
              <div class="preview-bar-row">
                <span>整体美感</span>
                <div class="preview-track"><span style="width: 90%"></span></div>
                <strong>4.5</strong>
              </div>
              <div class="preview-bar-row">
                <span>构图平衡</span>
                <div class="preview-track"><span style="width: 80%"></span></div>
                <strong>4.0</strong>
              </div>
              <div class="preview-bar-row">
                <span>色彩层次</span>
                <div class="preview-track"><span style="width: 88%"></span></div>
                <strong>4.5</strong>
              </div>
            </div>
          </div>

          <div class="preview-card preview-card--pair">
            <div class="preview-pair-thumbs">
              <div class="mini-frame mini-frame--a"><span>左图 A</span></div>
              <div class="mini-vs">VS</div>
              <div class="mini-frame mini-frame--b"><span>右图 B</span></div>
            </div>
            <div class="preview-pair-meta">
              <span class="preview-dot"></span>
              <span>多人质检一致率 <strong>94.2%</strong></span>
            </div>
          </div>
        </div>

        <div class="showcase-features">
          <span><v-icon size="15">mdi-check-decagram-outline</v-icon>单图多维评分</span>
          <span><v-icon size="15">mdi-compare-horizontal</v-icon>成对偏好对比</span>
          <span><v-icon size="15">mdi-shield-check-outline</v-icon>质检与复标</span>
        </div>
      </aside>

      <section class="auth-form-pane">
        <div class="auth-form-inner">
          <slot />
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.auth-canvas {
  min-height: calc(100svh - 62px);
  display: grid;
  place-items: center;
  padding: clamp(20px, 4vw, 44px) clamp(14px, 3vw, 24px);
  background:
    radial-gradient(ellipse 70% 55% at 20% 10%, rgba(56, 108, 224, 0.12), transparent 65%),
    radial-gradient(ellipse 60% 50% at 85% 90%, rgba(37, 99, 235, 0.08), transparent 60%),
    radial-gradient(#cbd5e1 0.75px, transparent 0.75px),
    #f3f6fc;
  background-size: auto, auto, 24px 24px, auto;
}

.auth-shell {
  width: min(100%, 960px);
  display: grid;
  grid-template-columns: minmax(0, 1.06fr) minmax(0, 0.94fr);
  background: #ffffff;
  border-radius: 22px;
  overflow: hidden;
  border: 1px solid rgba(15, 23, 42, 0.08);
  box-shadow:
    0 24px 60px -18px rgba(15, 29, 64, 0.16),
    0 4px 16px -4px rgba(15, 29, 64, 0.06);
}

.auth-showcase {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 28px;
  padding: clamp(28px, 3.6vw, 42px);
  background: linear-gradient(155deg, #0f1b35 0%, #172b54 52%, #1e3a73 100%);
  color: #f8fafc;
  overflow: hidden;
}

.showcase-grid {
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(255, 255, 255, 0.04) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255, 255, 255, 0.04) 1px, transparent 1px);
  background-size: 32px 32px;
  mask-image: linear-gradient(180deg, rgba(0, 0, 0, 0.75), rgba(0, 0, 0, 0.15));
  pointer-events: none;
}

.showcase-glow {
  position: absolute;
  border-radius: 50%;
  filter: blur(56px);
  pointer-events: none;
}

.showcase-glow--top {
  width: 240px;
  height: 240px;
  top: -70px;
  right: -60px;
  background: rgba(96, 165, 250, 0.28);
}

.showcase-glow--bottom {
  width: 220px;
  height: 220px;
  bottom: -80px;
  left: -50px;
  background: rgba(59, 130, 246, 0.22);
}

.showcase-top,
.showcase-preview,
.showcase-features {
  position: relative;
  z-index: 1;
}

.showcase-brand {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 24px;
}

.showcase-brand-icon {
  display: grid;
  place-items: center;
  width: 40px;
  height: 40px;
  border-radius: 12px;
  background: linear-gradient(135deg, #3b82f6, #2563eb);
  box-shadow: 0 8px 20px rgba(37, 99, 235, 0.42);
}

.showcase-brand-name {
  font-size: 1.15rem;
  font-weight: 750;
  letter-spacing: -0.01em;
  line-height: 1.2;
}

.showcase-brand-sub {
  font-size: 0.72rem;
  color: rgba(203, 213, 225, 0.78);
  letter-spacing: 0.04em;
  text-transform: uppercase;
  margin-top: 2px;
}

.showcase-headline {
  font-size: clamp(1.45rem, 2.2vw, 1.85rem);
  font-weight: 750;
  line-height: 1.3;
  letter-spacing: -0.02em;
  color: #ffffff;
}

.showcase-desc {
  margin-top: 10px;
  font-size: 0.9rem;
  line-height: 1.65;
  color: rgba(226, 232, 240, 0.78);
  max-width: 34ch;
}

.showcase-preview {
  display: grid;
  gap: 12px;
}

.preview-card {
  padding: 14px 16px;
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.12);
  backdrop-filter: blur(10px);
}

.preview-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.preview-tag {
  font-size: 0.74rem;
  font-weight: 600;
  color: #bfdbfe;
  background: rgba(59, 130, 246, 0.22);
  padding: 2px 8px;
  border-radius: 999px;
}

.preview-score {
  font-size: 0.85rem;
  font-weight: 700;
  color: #ffffff;
  font-variant-numeric: tabular-nums;
}

.preview-bars {
  display: grid;
  gap: 7px;
}

.preview-bar-row {
  display: grid;
  grid-template-columns: 56px minmax(0, 1fr) 26px;
  align-items: center;
  gap: 10px;
  font-size: 0.76rem;
  color: rgba(226, 232, 240, 0.85);
}

.preview-bar-row strong {
  text-align: right;
  font-weight: 650;
  color: #ffffff;
  font-variant-numeric: tabular-nums;
}

.preview-track {
  height: 6px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.14);
  overflow: hidden;
}

.preview-track > span {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #60a5fa, #38bdf8);
}

.preview-card--pair {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
}

.preview-pair-thumbs {
  display: flex;
  align-items: center;
  gap: 8px;
}

.mini-frame {
  width: 58px;
  height: 38px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  font-size: 0.68rem;
  font-weight: 600;
  color: rgba(255, 255, 255, 0.92);
  border: 1px solid rgba(255, 255, 255, 0.18);
}

.mini-frame--a {
  background: linear-gradient(135deg, rgba(96, 165, 250, 0.45), rgba(37, 99, 235, 0.35));
}

.mini-frame--b {
  background: linear-gradient(135deg, rgba(52, 211, 153, 0.38), rgba(16, 185, 129, 0.25));
}

.mini-vs {
  font-size: 0.68rem;
  font-weight: 700;
  color: rgba(191, 219, 254, 0.85);
}

.preview-pair-meta {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 0.78rem;
  color: rgba(226, 232, 240, 0.88);
}

.preview-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #34d399;
  box-shadow: 0 0 0 4px rgba(52, 211, 153, 0.22);
}

.showcase-features {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 16px;
  padding-top: 14px;
  border-top: 1px solid rgba(255, 255, 255, 0.12);
  font-size: 0.78rem;
  color: rgba(226, 232, 240, 0.84);
}

.showcase-features span {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.auth-form-pane {
  display: grid;
  place-items: center;
  padding: clamp(28px, 4.5vw, 48px) clamp(24px, 4vw, 46px);
  background: #ffffff;
}

.auth-form-inner {
  width: min(100%, 360px);
}

@media (max-width: 820px) {
  .auth-shell {
    grid-template-columns: minmax(0, 1fr);
    max-width: 460px;
  }

  .auth-showcase {
    padding: 24px;
    gap: 16px;
  }

  .showcase-brand {
    margin-bottom: 12px;
  }

  .showcase-preview {
    display: none;
  }
}
</style>
