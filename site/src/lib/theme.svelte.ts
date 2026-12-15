export type ThemeName = 'light' | 'dark';

/** The key the visitor's choice is kept under. The script in app.html reads the same key. */
const STORAGE_KEY = 'theme';

/**
 * The page's colour theme. It starts from the class the script in app.html
 * set before the page drew, and a choice the visitor makes is kept in this
 * browser. Without one, the page follows the device's setting.
 */
export class Theme {
	current: ThemeName = $state(currentTheme());

	toggle(): void {
		this.current = this.current === 'dark' ? 'light' : 'dark';
		document.documentElement.classList.toggle('dark', this.current === 'dark');
		try {
			localStorage.setItem(STORAGE_KEY, this.current);
		} catch {
			// Storage can be off or full. The choice still holds until the page is left.
		}
	}
}

function currentTheme(): ThemeName {
	return document.documentElement.classList.contains('dark') ? 'dark' : 'light';
}
