# Sample photos for mockups

Stock photos a mockup can use when a business has no photos of its own that I can find. Every photo shows a visible "Sample photo" tag until the business sends its own.

## Using one

Link `sample.css` from the mockup, wrap the photo in `.sample` and start the alt text with "Sample photo:":

```html
<link rel="stylesheet" href="../samples/sample.css">

<figure class="sample">
  <img src="../samples/plumbing-heating/pipe-fittings-960.webp"
       srcset="../samples/plumbing-heating/pipe-fittings-480.webp 480w, ../samples/plumbing-heating/pipe-fittings-960.webp 960w"
       sizes="(min-width: 800px) 480px, 100vw"
       width="960" height="640" alt="Sample photo: a plumber fitting pipework" loading="lazy">
</figure>
```

The tag is drawn by the stylesheet, so it appears wherever the wrapper does. A business's own photo is not wrapped, so it carries no tag. Give the mockup's footer the line "Photos marked Sample are stand-ins until you send your own."

Each photo is a 480 px and a 960 px wide WebP (`name-480.webp`, `name-960.webp`). Read the real height from the file, since the crops differ. The alt text suggested below says what is in the photo; start it with "Sample photo:".

## Trades

There are nine folders of four photos each: `plumbing-heating`, `electrical`, `building`, `garage`, `salon-barber`, `beauty`, `cafe-restaurant`, `clinic-wellness` and `shop`. They favour hands, tools and rooms over faces, so a mockup does not show strangers as the business's own people.

## Credits and licences

Unsplash and Pexels photos are free to use commercially without credit, but every photo is credited here anyway. Photos in `plumbing-heating` and `cafe-restaurant` are also used in the `trades/` and `restaurant/` demos, with the same credits.

### `plumbing-heating`

| Photo | Shows | Photographer | Licence |
| --- | --- | --- | --- |
| `boiler-service` | a heating engineer servicing a boiler | [МОБО Модульные Котельные](https://www.pexels.com/photo/34938442/) | [Pexels License](https://www.pexels.com/license/) |
| `radiator-valve` | a hand turning a radiator valve | [BOOM 💥 Photography](https://www.pexels.com/photo/12644994/) | [Pexels License](https://www.pexels.com/license/) |
| `pipe-fittings` | a plumber fitting pipework | [Anıl Karakaya](https://www.pexels.com/photo/6419128/) | [Pexels License](https://www.pexels.com/license/) |
| `shower-room` | a bathroom with a walk-in shower | [Max Vakhtbovych](https://www.pexels.com/photo/7018388/) | [Pexels License](https://www.pexels.com/license/) |

### `electrical`

| Photo | Shows | Photographer | Licence |
| --- | --- | --- | --- |
| `consumer-unit` | gloved hands wiring an electrical panel | [Toolmash Expo](https://unsplash.com/photos/PkHf7BUWbtk) | [Unsplash License](https://unsplash.com/license) |
| `clamp-meter` | a clamp meter, pliers and cables on a tiled floor | [Hobi industri](https://unsplash.com/photos/NLBJ2I0lNr4) | [Unsplash License](https://unsplash.com/license) |
| `pliers` | three pairs of pliers on a wooden bench | [JESHOOTS.COM](https://unsplash.com/photos/VdOO4_HFTWM) | [Unsplash License](https://unsplash.com/license) |
| `hand-tools` | spanners and screwdrivers laid out on a table | [Elena Rouame](https://unsplash.com/photos/9JU2CKqtw0M) | [Unsplash License](https://unsplash.com/license) |

### `building`

| Photo | Shows | Photographer | Licence |
| --- | --- | --- | --- |
| `brick-laying` | a hand setting a brick beside a trowel | [Defrino Maasy](https://unsplash.com/photos/ztdLZIanrXc) | [Unsplash License](https://unsplash.com/license) |
| `trowel` | a trowel and a half-built brick wall | [Gowtham AGM](https://unsplash.com/photos/MXPWld5uysw) | [Unsplash License](https://unsplash.com/license) |
| `block-wall` | hands building a block wall with cement | [Solømen](https://unsplash.com/photos/i6V6diaf71A) | [Unsplash License](https://unsplash.com/license) |
| `site-work` | builders working on a construction site | [Sim Kimhort](https://unsplash.com/photos/l1gQdqVXN-I) | [Unsplash License](https://unsplash.com/license) |

### `garage`

| Photo | Shows | Photographer | Licence |
| --- | --- | --- | --- |
| `engine-bay` | hands holding a spanner at a car engine | [Christian Buehner](https://unsplash.com/photos/Fd6osyVbtG4) | [Unsplash License](https://unsplash.com/license) |
| `lift` | a car raised on a lift in a workshop | [KC Shum](https://unsplash.com/photos/Hv_gKPOXmwE) | [Unsplash License](https://unsplash.com/license) |
| `spanners` | spanners in an open tool drawer | [Isabela Kronemberger](https://unsplash.com/photos/OegFhZfw6Ok) | [Unsplash License](https://unsplash.com/license) |
| `workshop` | a workshop with a vehicle lift and a workbench | [Kato Blackmore](https://unsplash.com/photos/KhF58h0hTbc) | [Unsplash License](https://unsplash.com/license) |

### `salon-barber`

| Photo | Shows | Photographer | Licence |
| --- | --- | --- | --- |
| `scissors` | hair scissors resting on a jar | [Andreas Schantl](https://unsplash.com/photos/7_GLzkCasEE) | [Unsplash License](https://unsplash.com/license) |
| `cutting` | a stylist cutting hair, in black and white | [Gabriela](https://unsplash.com/photos/el9O2EEmp0k) | [Unsplash License](https://unsplash.com/license) |
| `trim` | hands trimming long hair with scissors and a comb | [John Rodriguez](https://unsplash.com/photos/UT7eVB7B0hE) | [Unsplash License](https://unsplash.com/license) |
| `scissors-in-hand` | a hand holding hair scissors | [Daria Andriianova](https://unsplash.com/photos/Dq2CoSqalnM) | [Unsplash License](https://unsplash.com/license) |

### `beauty`

| Photo | Shows | Photographer | Licence |
| --- | --- | --- | --- |
| `nails-pink` | a hand with light pink nails on a soft white rug | [Chelson Tamares](https://unsplash.com/photos/vtQHwU4F13s) | [Unsplash License](https://unsplash.com/license) |
| `nail-polish` | hands with pink nail polish holding a bottle | [Element5 Digital](https://unsplash.com/photos/Xf7o2W7qgP0) | [Unsplash License](https://unsplash.com/license) |
| `manicure` | a nail technician painting a client's nails | [Stefan Lehner](https://unsplash.com/photos/IYa5Dnj9qWE) | [Unsplash License](https://unsplash.com/license) |
| `nail-care` | a manicure in progress | [Kris Atomic](https://unsplash.com/photos/Xa8fX8bQCgs) | [Unsplash License](https://unsplash.com/license) |

### `cafe-restaurant`

| Photo | Shows | Photographer | Licence |
| --- | --- | --- | --- |
| `barista` | a barista making coffee | [Joey Zhou](https://unsplash.com/photos/c0nwj_lC9jk) | [Unsplash License](https://unsplash.com/license) |
| `seafood-chowder` | a bowl of seafood chowder | [Helgi Olgeirsson](https://unsplash.com/photos/bRhFobbyOsA) | [Unsplash License](https://unsplash.com/license) |
| `full-irish` | a full Irish breakfast on a plate | [Jonathan Farber](https://unsplash.com/photos/W3cKs5KeT2c) | [Unsplash License](https://unsplash.com/license) |
| `dining-room` | a dining room with tables set | [Chesley McCarty](https://unsplash.com/photos/ZimlF1xeZ8k) | [Unsplash License](https://unsplash.com/license) |

### `clinic-wellness`

| Photo | Shows | Photographer | Licence |
| --- | --- | --- | --- |
| `leg-massage` | hands giving a leg massage on a blue towel | [Bas Peperzak](https://unsplash.com/photos/J1trUf0Lj3Q) | [Unsplash License](https://unsplash.com/license) |
| `hand-massage` | hands giving a hand massage on a soft towel | [THLT LCX](https://unsplash.com/photos/ubeslMfS1lk) | [Unsplash License](https://unsplash.com/license) |
| `forearm-treatment` | hands treating a forearm with gentle pressure | [Stephen Olmo](https://unsplash.com/photos/YBfzGCJjLuI) | [Unsplash License](https://unsplash.com/license) |
| `back-massage` | a therapist giving a back massage in a bright room | [Jakub Klucký](https://unsplash.com/photos/7yeqemd-p90) | [Unsplash License](https://unsplash.com/license) |

### `shop`

| Photo | Shows | Photographer | Licence |
| --- | --- | --- | --- |
| `bright-shop` | a bright shop with clothes on open shelves | [A65 Design](https://unsplash.com/photos/1eJVSUfT5yA) | [Unsplash License](https://unsplash.com/license) |
| `clothes-rails` | clothes rails in a shop with large windows | [charlesdeluvio](https://unsplash.com/photos/_4K7BwaHUGc) | [Unsplash License](https://unsplash.com/license) |
| `shop-counter` | a shop interior with pendant lights and a display table | [Clark Street Mercantile](https://unsplash.com/photos/P3pI6xzovu0) | [Unsplash License](https://unsplash.com/license) |
| `shop-floor` | a shop floor with clothes rails and a mirror | [Clark Street Mercantile](https://unsplash.com/photos/qnKhZJPKFD8) | [Unsplash License](https://unsplash.com/license) |
