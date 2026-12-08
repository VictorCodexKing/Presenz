import { evaluateGeofence, haversineMeters } from '../geo';

const OFFICE = { latitude: 3.157764, longitude: 101.711861, radius_meters: 50 };
const MAX_ACC = 30;

describe('haversineMeters', () => {
  it('is ~0 for identical points', () => {
    expect(haversineMeters(3.1, 101.7, 3.1, 101.7)).toBeCloseTo(0, 5);
  });

  it('matches a known distance (approx 111.2m per 0.001 deg latitude)', () => {
    const d = haversineMeters(3.1, 101.7, 3.101, 101.7);
    expect(d).toBeGreaterThan(108);
    expect(d).toBeLessThan(114);
  });
});

describe('evaluateGeofence', () => {
  it('allows a precise fix at the office center', () => {
    const r = evaluateGeofence(
      { latitude: OFFICE.latitude, longitude: OFFICE.longitude, accuracy: 8 },
      OFFICE,
      MAX_ACC
    );
    expect(r.allowed).toBe(true);
    expect(r.reason).toBe('ok');
  });

  it('blocks when accuracy is worse than the max (even if inside radius)', () => {
    const r = evaluateGeofence(
      { latitude: OFFICE.latitude, longitude: OFFICE.longitude, accuracy: 45 },
      OFFICE,
      MAX_ACC
    );
    expect(r.allowed).toBe(false);
    expect(r.reason).toBe('poor_accuracy');
  });

  it('blocks when outside the radius', () => {
    // ~222m north of the office
    const r = evaluateGeofence(
      { latitude: OFFICE.latitude + 0.002, longitude: OFFICE.longitude, accuracy: 8 },
      OFFICE,
      MAX_ACC
    );
    expect(r.allowed).toBe(false);
    expect(r.reason).toBe('out_of_bounds');
    expect(r.distanceMeters).toBeGreaterThan(200);
  });

  it('allows a fix just inside the radius', () => {
    // ~33m north — inside the 50m radius
    const r = evaluateGeofence(
      { latitude: OFFICE.latitude + 0.0003, longitude: OFFICE.longitude, accuracy: 10 },
      OFFICE,
      MAX_ACC
    );
    expect(r.allowed).toBe(true);
  });
});
