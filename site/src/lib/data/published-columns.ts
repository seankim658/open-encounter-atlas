/**
 * The columns of each published file the site reads, as the data dictionary
 * documents them, in its order.
 *
 * The dictionary says in words when a column can be empty, sometimes for a
 * group of columns at once, so which columns can be empty is declared here.
 * A test fails when a name or type here differs from the dictionary.
 */

import { nullable, required, type RowOf } from './parquet-rows';

const PROVENANCE = {
	source_repository: required('string'),
	source_release: required('string'),
	config_sha256: required('string'),
	pipeline_version: required('string')
} as const;

export const EVENT_COLUMNS = {
	date: required('date'),
	event_key: required('string'),
	encounter_key: nullable('string'),
	address: required('string'),
	callsign: nullable('string'),
	aircraft_type: nullable('string'),
	start_utc: required('timestamp, UTC'),
	end_utc: required('timestamp, UTC'),
	advisories: required('list of string'),
	// An event that names no threat has an empty list, not an empty value.
	threat_addresses: required('list of string'),
	threat_method: nullable('string'),
	lat: required('double'),
	lon: required('double'),
	altitude_ft: nullable('int32'),
	// Every closest-approach column is empty when cpa_method is.
	cpa_threat_address: nullable('string'),
	cpa_utc: nullable('timestamp, UTC'),
	cpa_horizontal_nm: nullable('double'),
	cpa_vertical_ft: nullable('int32'),
	cpa_slant_ft: nullable('int32'),
	cpa_method: nullable('string'),
	cpa_max_gap_s: nullable('int32'),
	cpa_at_data_edge: nullable('boolean'),
	vertical_rate_start_fpm: nullable('int32'),
	vertical_rate_later_fpm: nullable('int32'),
	...PROVENANCE
} as const;

export const MESSAGE_COLUMNS = {
	date: required('date'),
	event_key: required('string'),
	address: required('string'),
	time_utc: required('timestamp, UTC'),
	advisory: required('string'),
	advisory_complement: nullable('string'),
	threat_identity_type: required('string'),
	threat_address: nullable('string'),
	lat: nullable('double'),
	lon: nullable('double'),
	altitude_ft: nullable('int32'),
	on_ground: required('boolean'),
	...PROVENANCE
} as const;

export const CLIP_COLUMNS = {
	date: required('date'),
	address: required('string'),
	event_key: required('string'),
	time_utc: required('timestamp, UTC'),
	lat: required('double'),
	lon: required('double'),
	baro_altitude_ft: nullable('int32'),
	on_ground: required('boolean'),
	geom_altitude_ft: nullable('int32'),
	ground_speed_kt: nullable('double'),
	track_deg: nullable('double'),
	baro_rate_fpm: nullable('int32'),
	position_source: nullable('string'),
	// The reported state is empty on every point that does not report it.
	squawk: nullable('string'),
	emergency: nullable('string'),
	category: nullable('string'),
	selected_altitude_ft: nullable('int32'),
	selected_heading_deg: nullable('double'),
	altimeter_setting_hpa: nullable('double'),
	autopilot_modes: nullable('list of string'),
	position_accuracy_nac_p: nullable('int32'),
	...PROVENANCE
} as const;

// Every database value is empty where adsb.lol's database has none.
export const AIRCRAFT_COLUMNS = {
	date: required('date'),
	address: required('string'),
	registration: nullable('string'),
	aircraft_type: nullable('string'),
	type_description: nullable('string'),
	owner_operator: nullable('string'),
	year_built: nullable('int32'),
	database_flags: nullable('list of string'),
	...PROVENANCE
} as const;

export type EventRow = RowOf<typeof EVENT_COLUMNS>;
export type MessageRow = RowOf<typeof MESSAGE_COLUMNS>;
export type ClipRow = RowOf<typeof CLIP_COLUMNS>;
export type AircraftRow = RowOf<typeof AIRCRAFT_COLUMNS>;

/** The columns every published row records where it came from. */
export type Provenance = RowOf<typeof PROVENANCE> & { date: string };
