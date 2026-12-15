type HeroProps = {
  onStartExploring: () => void;
};

export function Hero({ onStartExploring }: HeroProps) {
  return (
    <section className="hero-stage" id="home" aria-labelledby="hero-title">
      <div className="hero-copy-block">
        <p className="hero-kicker">NISAR-BASED EARTH OBSERVATION</p>
        <h1 id="hero-title"><b>SAR</b>Guardian</h1>
        <p className="hero-subtitle">NISAR surface-change screening</p>
        <p className="hero-description">
          Use NISAR radar observations to check where the ground surface may be changing.
          Choose an area and review the evidence for that area, including the limits of the data.
        </p>
        <div className="hero-actions">
          <button className="hero-primary-action" type="button" onClick={onStartExploring}>Start exploring <span aria-hidden="true">→</span></button>
          <a className="hero-secondary-action" href="#how-it-works">How it works</a>
        </div>
      </div>
      <div className="hero-side-note" aria-hidden="true">
        <span className="hero-side-rule" />
        <span>NISAR SURFACE-CHANGE SCREENING</span>
      </div>
    </section>
  );
}
