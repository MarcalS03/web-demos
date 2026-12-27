<?php
/**
 * Tidewell block theme setup: the stylesheet, the quote form script and a pattern category.
 */

add_action( 'after_setup_theme', function () {
	add_theme_support( 'editor-styles' );
	add_editor_style( 'style.css' );
} );

add_action( 'wp_enqueue_scripts', function () {
	$version = wp_get_theme()->get( 'Version' );
	wp_enqueue_style( 'tidewell-style', get_stylesheet_uri(), array(), $version );
	wp_enqueue_script(
		'tidewell-quote-form',
		get_theme_file_uri( 'assets/js/quote-form.js' ),
		array(),
		$version,
		array( 'in_footer' => true, 'strategy' => 'defer' )
	);
} );

add_action( 'init', function () {
	register_block_pattern_category( 'tidewell', array( 'label' => __( 'Tidewell sections', 'tidewell-block-theme' ) ) );
} );

// The page uses no emoji, so skip WordPress's emoji detection script and styles.
add_action( 'init', function () {
	remove_action( 'wp_head', 'print_emoji_detection_script', 7 );
	remove_action( 'wp_print_styles', 'print_emoji_styles' );
} );
