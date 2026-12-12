### Real photos (Fashionpedia val): search with a cropped garment

| Model | mAP@10 | P@10 | hit@10 | nDCG@10 | macro mAP@10 | zero-shot top-1 | zero-shot top-3 |
|---|---|---|---|---|---|---|---|
| fashion-clip | 0.419 | 0.483 | 0.774 | 0.491 | 0.348 | 0.555 | 0.734 |
| clip-laion2b | 0.411* | 0.480 | 0.790* | 0.490 | 0.343 | 0.550 | 0.715 |
| marqo-fashion-siglip | 0.484* | 0.547* | 0.835* | 0.561 | 0.399 | 0.655* | 0.827 |
| resnet50-imagenet | 0.240* | 0.302* | 0.589* | 0.305 | 0.185 | n/a | n/a |

1763 garments from 895 photos. `*` = the 95% paired-bootstrap interval of the difference to `fashion-clip` excludes 0. Macro = mean over categories.

### Real photos: mAP@10 by category (crops)

| Category | fashion-clip | clip-laion2b | marqo-fashion-siglip | resnet50-imagenet |
|---|---|---|---|---|
| bag, wallet (150) | 0.605 | 0.569 | 0.690 | 0.127 |
| belt (72) | 0.137 | 0.093 | 0.226 | 0.001 |
| cardigan (12) | 0.063 | 0.101 | 0.159 | 0.004 |
| coat (104) | 0.159 | 0.169 | 0.152 | 0.078 |
| dress (150) | 0.284 | 0.303 | 0.346 | 0.107 |
| glasses (14) | 0.966 | 0.961 | 0.871 | 0.388 |
| glove (15) | 0.000 | 0.001 | 0.003 | 0.000 |
| hat (63) | 0.363 | 0.371 | 0.370 | 0.277 |
| headband, head covering, hair accessory (27) | 0.006 | 0.011 | 0.009 | 0.047 |
| jacket (150) | 0.218 | 0.222 | 0.278 | 0.128 |
| jumpsuit (21) | 0.026 | 0.029 | 0.057 | 0.008 |
| pants (150) | 0.755 | 0.717 | 0.848 | 0.652 |
| scarf (44) | 0.584 | 0.489 | 0.671 | 0.140 |
| shirt, blouse (96) | 0.397 | 0.396 | 0.523 | 0.418 |
| shoe (150) | 0.667 | 0.649 | 0.584 | 0.552 |
| shorts (100) | 0.409 | 0.439 | 0.395 | 0.162 |
| skirt (150) | 0.327 | 0.313 | 0.481 | 0.124 |
| sweater (21) | 0.129 | 0.160 | 0.174 | 0.071 |
| tights, stockings (102) | 0.666 | 0.662 | 0.862 | 0.297 |
| top, t-shirt, sweatshirt (150) | 0.457 | 0.465 | 0.569 | 0.287 |
| vest (22) | 0.083 | 0.093 | 0.110 | 0.009 |

### Fashionpedia category to catalogue article types

| Category | Crops | Article types |
|---|---|---|
| bag, wallet | 150 | Handbags, Wallets, Backpacks, Clutches, Duffel Bag, Laptop Bag, Messenger Bag, Mobile Pouch, Waist Pouch, Rucksacks, Tablet Sleeve, Trolley Bag |
| belt | 72 | Belts |
| cardigan | 12 | Sweaters, Shrug |
| coat | 104 | Jackets, Rain Jacket, Blazers |
| dress | 150 | Dresses |
| glasses | 14 | Sunglasses |
| glove | 15 | Gloves |
| hat | 63 | Caps, Hat |
| headband, head covering, hair accessory | 27 | Headband, Hair Accessory |
| jacket | 150 | Jackets, Blazers, Rain Jacket, Nehru Jackets |
| jumpsuit | 21 | Jumpsuit, Rompers |
| pants | 150 | Trousers, Jeans, Track Pants, Leggings, Jeggings, Capris, Lounge Pants, Rain Trousers |
| scarf | 44 | Scarves, Stoles, Mufflers, Dupatta |
| shirt, blouse | 96 | Shirts, Tops, Tunics |
| shoe | 150 | Casual Shoes, Sports Shoes, Formal Shoes, Heels, Flats, Sandals, Flip Flops, Sports Sandals |
| shorts | 100 | Shorts, Lounge Shorts |
| skirt | 150 | Skirts |
| sweater | 21 | Sweaters, Sweatshirts |
| tights, stockings | 102 | Stockings, Tights, Leggings |
| top, t-shirt, sweatshirt | 150 | Tshirts, Tops, Sweatshirts, Camisoles, Lounge Tshirts |
| vest | 22 | Waistcoat |
