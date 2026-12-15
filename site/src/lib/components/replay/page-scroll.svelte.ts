/** Stop the page behind a view fixed over it from scrolling while the calling component is mounted. */
export function holdPageStill(): void {
	$effect(() => {
		const root = document.documentElement;
		const before = root.style.overflow;
		root.style.overflow = 'hidden';
		return () => {
			root.style.overflow = before;
		};
	});
}
