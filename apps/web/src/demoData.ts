export const demoCase = {
  id: 'demo-case-landslide',
  title: 'Langtang landslide case study',
  summary: 'Demo case showing the site investigation flow.',
  maturity: 'PROVISIONAL',
};

export const demoFinding = {
  measurement: { value: 9.2, unit: 'mm/day' },
  uncertainty: { value: 2.1, unit: 'mm/day' },
  observability: { geometry_status: 'usable' },
  persistence: { temporal: '0.88' },
  interpretation: 'The DEMO record shows the investigation flow for a landslide case study. It is not a scientific result.',
  limitations: [
    'Representative fixture only.',
    'No operational NISAR product is connected in this demo stage.',
  ],
};
