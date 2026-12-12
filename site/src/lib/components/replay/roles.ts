import type { Role } from '#lib/replay/event-view.js';

/** The colour classes each part an aircraft plays in an event is drawn in. */
export const ROLE_STROKE: Record<Role, string> = {
	advisory: 'stroke-advisory',
	threat: 'stroke-threat',
	nearby: 'stroke-nearby'
};

export const ROLE_FILL: Record<Role, string> = {
	advisory: 'fill-advisory',
	threat: 'fill-threat',
	nearby: 'fill-nearby'
};

export const ROLE_BACKGROUND: Record<Role, string> = {
	advisory: 'bg-advisory',
	threat: 'bg-threat',
	nearby: 'bg-nearby'
};
