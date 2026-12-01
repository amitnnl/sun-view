<?php
/**
 * Plugin Name: Hotel Sun Plaza ERP Bridge
 * Plugin URI:  https://hotelsunplaza.in/
 * Description: Connects hotelsunplaza.in (WordPress) with Hotel Sun Plaza FastAPI ERP for live room availability, instant direct room bookings, menu display & table reservations.
 * Version:     1.0.0
 * Author:      Hotel Sun Plaza Narnaul
 * License:     GPL-2.0+
 */

if ( ! defined( 'ABSPATH' ) ) {
    exit;
}

define( 'SUNPLAZA_ERP_OPTION_URL', 'sunplaza_erp_api_base_url' );

/**
 * Register Settings page under Settings -> Sun Plaza ERP.
 */
add_action( 'admin_menu', function () {
    add_options_page(
        'Hotel Sun Plaza ERP',
        'Sun Plaza ERP',
        'manage_options',
        'sunplaza-erp-settings',
        'sunplaza_erp_render_settings_page'
    );
} );

add_action( 'admin_init', function () {
    register_setting( 'sunplaza_erp_settings_group', SUNPLAZA_ERP_OPTION_URL, array(
        'type'              => 'string',
        'sanitize_callback' => 'esc_url_raw',
        'default'           => 'http://localhost:8000/api/v1',
    ) );
} );

function sunplaza_erp_get_api_base() {
    $url = get_option( SUNPLAZA_ERP_OPTION_URL, 'http://localhost:8000/api/v1' );
    return untrailingslashit( esc_url_raw( $url ) );
}

function sunplaza_erp_render_settings_page() {
    if ( ! current_user_can( 'manage_options' ) ) {
        return;
    }
    ?>
    <div class="wrap">
        <h1>Hotel Sun Plaza ERP Integration</h1>
        <p>Connect your WordPress pages on <strong>hotelsunplaza.in</strong> directly to your FastAPI + MySQL ERP.</p>
        <form method="post" action="options.php">
            <?php settings_fields( 'sunplaza_erp_settings_group' ); ?>
            <table class="form-table">
                <tr>
                    <th scope="row"><label for="sunplaza_erp_api_base_url">ERP API v1 Base URL</label></th>
                    <td>
                        <input
                            name="<?php echo esc_attr( SUNPLAZA_ERP_OPTION_URL ); ?>"
                            id="sunplaza_erp_api_base_url"
                            type="url"
                            class="regular-text"
                            value="<?php echo esc_attr( sunplaza_erp_get_api_base() ); ?>"
                            placeholder="https://erp.hotelsunplaza.in/api/v1"
                        />
                        <p class="description">Use your public HTTPS ERP API URL in production (or http://localhost:8000/api/v1 locally).</p>
                    </td>
                </tr>
            </table>
            <?php submit_button( 'Save ERP Connection' ); ?>
        </form>
        <hr />
        <h2>Available WordPress Shortcodes</h2>
        <ul>
            <li><code>[sunplaza_booking_widget]</code> — Live room availability search + online reservation form.</li>
            <li><code>[sunplaza_rooms_live]</code> — Dynamic room categories &amp; tariffs from MySQL PMS.</li>
            <li><code>[sunplaza_table_booking]</code> — Restaurant dining table reservation form.</li>
        </ul>
    </div>
    <?php
}

/**
 * Shortcode 1: [sunplaza_rooms_live]
 */
add_shortcode( 'sunplaza_rooms_live', function () {
    $api = sunplaza_erp_get_api_base();
    $response = wp_remote_get( $api . '/public/property', array( 'timeout' => 8 ) );
    if ( is_wp_error( $response ) ) {
        return '<p>Unable to load live rooms at the moment. Please call +91 94682 94700.</p>';
    }
    $body = json_decode( wp_remote_retrieve_body( $response ), true );
    $room_types = isset( $body['data']['room_types'] ) && is_array( $body['data']['room_types'] ) ? $body['data']['room_types'] : array();
    if ( empty( $room_types ) ) {
        return '<p>No active room categories configured.</p>';
    }

    ob_start();
    echo '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:18px;">';
    foreach ( $room_types as $rt ) {
        echo '<div style="border:1px solid #d4af37;border-radius:10px;padding:18px;background:#0f172a;color:#f8fafc;">';
        echo '<h3 style="margin:0 0 6px 0;color:#fbbf24;">' . esc_html( $rt['name'] ) . '</h3>';
        echo '<p style="font-size:13px;opacity:0.85;margin:0 0 8px 0;">' . esc_html( $rt['bed_configuration'] ) . ' &bull; Max ' . intval( $rt['max_total_occupancy'] ) . ' Guests</p>';
        if ( ! empty( $rt['description'] ) ) {
            echo '<p style="font-size:13px;opacity:0.9;">' . esc_html( $rt['description'] ) . '</p>';
        }
        echo '<div style="font-size:18px;font-weight:700;color:#fbbf24;margin-top:10px;">INR ' . esc_html( $rt['base_price'] ) . ' <span style="font-size:12px;font-weight:400;">/ night</span></div>';
        echo '</div>';
    }
    echo '</div>';
    return ob_get_clean();
} );

/**
 * Shortcode 2: [sunplaza_booking_widget]
 */
add_shortcode( 'sunplaza_booking_widget', function () {
    $api = esc_url( sunplaza_erp_get_api_base() );
    $today = gmdate( 'Y-m-d' );
    $tomorrow = gmdate( 'Y-m-d', strtotime( '+1 day' ) );
    ob_start();
    ?>
    <div id="sunplaza-booking-widget" style="max-width:560px;border:1px solid #d4af37;border-radius:12px;padding:22px;background:#0f172a;color:#f8fafc;">
        <h3 style="margin-top:0;color:#fbbf24;">Book Direct — Hotel Sun Plaza, Narnaul</h3>
        <form id="sp-room-form" style="display:grid;gap:10px;">
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;">
                <label style="font-size:12px;">Check-In <input type="date" id="sp-ci" value="<?php echo esc_attr( $today ); ?>" required style="width:100%;padding:8px;" /></label>
                <label style="font-size:12px;">Check-Out <input type="date" id="sp-co" value="<?php echo esc_attr( $tomorrow ); ?>" required style="width:100%;padding:8px;" /></label>
            </div>
            <div id="sp-avail-box" style="font-size:13px;padding:8px;border-radius:6px;background:#1e293b;">Checking live availability...</div>
            <input type="text" id="sp-name" placeholder="Full Name" required style="padding:9px;" />
            <input type="text" id="sp-phone" placeholder="Mobile Number" required style="padding:9px;" />
            <input type="email" id="sp-email" placeholder="Email (Optional)" style="padding:9px;" />
            <button type="submit" style="padding:11px;background:#f59e0b;color:#0f172a;font-weight:700;border:none;border-radius:8px;cursor:pointer;">Confirm Online Reservation</button>
            <div id="sp-book-result" style="font-size:13px;"></div>
        </form>
    </div>
    <script>
    (function(){
      var api = <?php echo wp_json_encode( $api ); ?>;
      var ci = document.getElementById('sp-ci'), co = document.getElementById('sp-co'), box = document.getElementById('sp-avail-box');
      function loadAvail(){
        fetch(api + '/public/availability?check_in_date=' + encodeURIComponent(ci.value) + '&check_out_date=' + encodeURIComponent(co.value))
          .then(function(r){ return r.json(); })
          .then(function(j){
            var q = (j && j.data) ? j.data : [];
            box.textContent = q.length ? (q.length + ' room(s) available — starting INR ' + q[0].total_estimate + ' (incl. GST)') : 'No rooms available for selected dates.';
          })
          .catch(function(){ box.textContent = 'Live availability check unavailable.'; });
      }
      ci.addEventListener('change', loadAvail);
      co.addEventListener('change', loadAvail);
      loadAvail();

      document.getElementById('sp-room-form').addEventListener('submit', function(e){
        e.preventDefault();
        var resEl = document.getElementById('sp-book-result');
        resEl.textContent = 'Booking...';
        fetch(api + '/public/reservations', {
          method: 'POST',
          headers: {'Content-Type':'application/json'},
          body: JSON.stringify({
            full_name: document.getElementById('sp-name').value,
            mobile_number: document.getElementById('sp-phone').value,
            email: document.getElementById('sp-email').value || null,
            check_in_date: ci.value,
            check_out_date: co.value,
            idempotency_key: 'wp-' + Date.now()
          })
        }).then(function(r){ return r.json().then(function(d){ return {ok:r.ok, data:d}; }); })
          .then(function(res){
            if(!res.ok){ resEl.style.color='#f87171'; resEl.textContent = (res.data.error && res.data.error.message) || 'Booking failed'; return; }
            resEl.style.color='#34d399';
            resEl.textContent = 'Confirmed! Booking Ref: ' + res.data.data.booking_ref + ' (Room ' + res.data.data.room_number + ')';
            loadAvail();
          }).catch(function(){ resEl.style.color='#f87171'; resEl.textContent='Network error connecting to ERP.'; });
      });
    })();
    </script>
    <?php
    return ob_get_clean();
} );

/**
 * Shortcode 3: [sunplaza_table_booking]
 */
add_shortcode( 'sunplaza_table_booking', function () {
    $api = esc_url( sunplaza_erp_get_api_base() );
    $today = gmdate( 'Y-m-d' );
    ob_start();
    ?>
    <div id="sunplaza-table-widget" style="max-width:520px;border:1px solid #d4af37;border-radius:12px;padding:22px;background:#0f172a;color:#f8fafc;">
        <h3 style="margin-top:0;color:#fbbf24;">Reserve a Dining Table</h3>
        <form id="sp-table-form" style="display:grid;gap:10px;">
            <input type="text" id="spt-name" placeholder="Guest Name" required style="padding:9px;" />
            <input type="text" id="spt-phone" placeholder="Mobile Number" required style="padding:9px;" />
            <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;">
                <input type="date" id="spt-date" value="<?php echo esc_attr( $today ); ?>" required style="padding:8px;" />
                <input type="time" id="spt-time" value="19:30" required style="padding:8px;" />
                <input type="number" id="spt-pax" value="4" min="1" max="30" required style="padding:8px;" />
            </div>
            <button type="submit" style="padding:11px;background:#f59e0b;color:#0f172a;font-weight:700;border:none;border-radius:8px;cursor:pointer;">Reserve Table</button>
            <div id="spt-result" style="font-size:13px;"></div>
        </form>
    </div>
    <script>
    (function(){
      var api = <?php echo wp_json_encode( $api ); ?>;
      document.getElementById('sp-table-form').addEventListener('submit', function(e){
        e.preventDefault();
        var t = document.getElementById('spt-time').value || '19:30';
        var parts = t.split(':');
        var endH = String((parseInt(parts[0],10) + 1) % 24).padStart(2,'0');
        var outEl = document.getElementById('spt-result');
        outEl.textContent = 'Submitting...';
        fetch(api + '/public/table-reservations', {
          method: 'POST',
          headers: {'Content-Type':'application/json'},
          body: JSON.stringify({
            customer_name: document.getElementById('spt-name').value,
            customer_phone: document.getElementById('spt-phone').value,
            party_size: parseInt(document.getElementById('spt-pax').value, 10),
            reservation_date: document.getElementById('spt-date').value,
            start_time: t + ':00',
            end_time: endH + ':' + (parts[1] || '00') + ':00'
          })
        }).then(function(r){ return r.json().then(function(d){ return {ok:r.ok, data:d}; }); })
          .then(function(res){
            if(!res.ok){ outEl.style.color='#f87171'; outEl.textContent='Booking failed'; return; }
            outEl.style.color='#34d399';
            outEl.textContent = 'Table Reserved! Ref: ' + res.data.data.reservation_code;
          }).catch(function(){ outEl.style.color='#f87171'; outEl.textContent='Network error.'; });
      });
    })();
    </script>
    <?php
    return ob_get_clean();
} );
