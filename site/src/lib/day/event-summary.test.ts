import { describe, expect, it } from 'vitest';
import { readParquetRows } from '#lib/data/parquet-rows.js';
import { EVENT_COLUMNS, type EventRow } from '#lib/data/published-columns.js';
import { readFixture } from '#lib/testing/fixtures.js';
import { encounterClosest, encounterNote, eventSummary } from './event-summary';

const EVENTS_PATH = 'ra/events/2026-11-29.parquet';
const events = await readParquetRows((await readFixture(EVENTS_PATH)).buffer, EVENT_COLUMNS, {
	path: EVENTS_PATH
});

function eventOf(address: string): EventRow {
	const event = events.find((each) => each.address === address);
	if (event === undefined) throw new Error(`the fixture has no event of ${address}`);
	return event;
}

const JIA = eventOf('a71aa5');
const PDT = eventOf('a8c6e8');
const UNPAIRED = eventOf('a2c205');

describe('eventSummary', () => {
	it('names the partner as a threat that was also advised', () => {
		const summary = eventSummary(JIA, events);

		expect(summary.time).toBe('01:58:34');
		expect(summary.threats).toEqual([
			{ address: 'a8c6e8', callsign: 'PDT5829', alsoAdvised: true }
		]);
		expect(summary.closest).toEqual({
			kind: 'measured',
			text: '0.52 nm · 213 ft',
			horizontal: '0.52 nm',
			vertical: '213 ft',
			atDataEdge: false
		});
		expect(summary.position).toBe('35.519° N, 80.994° W');
		expect(summary.altitude).toBe('6,600 ft');
		expect(summary.replay).toEqual({ date: '2026-11-29', address: 'a71aa5', time: '01:58:34.2' });
	});

	it('says why an event without a threat has no closest approach', () => {
		const summary = eventSummary(UNPAIRED, events);

		expect(summary.threats).toEqual([]);
		expect(summary.closest).toEqual({
			kind: 'not-computed',
			reason: 'not computed, no threat reported'
		});
	});

	it('marks a closest approach at the edge of the data', () => {
		const summary = eventSummary({ ...JIA, cpa_at_data_edge: true }, events);

		expect(summary.closest).toMatchObject({ kind: 'measured', atDataEdge: true });
	});

	it('names a threat that has no event of its own by its address alone', () => {
		const namingOther = { ...UNPAIRED, threat_addresses: ['a12345'] };

		const summary = eventSummary(namingOther, events);

		expect(summary.threats).toEqual([{ address: 'a12345', callsign: null, alsoAdvised: false }]);
		expect(summary.closest).toEqual({
			kind: 'not-computed',
			reason: 'not computed, the tracks do not support it'
		});
	});
});

describe('encounterNote', () => {
	it('says when each aircraft named the other', () => {
		expect(encounterNote([JIA, PDT])).toBe('each aircraft named the other as its threat');
	});

	it('says when only one aircraft named the other', () => {
		expect(encounterNote([JIA, { ...PDT, threat_addresses: [] }])).toBe(
			'one aircraft named the other as its threat'
		);
	});
});

describe('encounterClosest', () => {
	it('takes the smaller of the closest approaches the two events give each other', () => {
		const nearer = { ...PDT, cpa_slant_ft: 1, cpa_horizontal_nm: 0.1, cpa_vertical_ft: 50 };

		expect(encounterClosest([JIA, nearer])).toMatchObject({ horizontal: '0.10 nm' });
	});

	it('leaves out a closest approach to another aircraft', () => {
		const other = { cpa_threat_address: 'a00001', cpa_slant_ft: 1, cpa_horizontal_nm: 0.1 };

		expect(encounterClosest([{ ...JIA, ...other }, PDT])).toMatchObject({ horizontal: '0.52 nm' });
		expect(
			encounterClosest([
				{ ...JIA, ...other },
				{ ...PDT, ...other }
			]).kind
		).toBe('not-computed');
	});
});
