# The Playlist Pipeline: Reconstructing the Historical Music Programming of the Indonesian Programme of Radio Netherlands Wereldomroep

One of the most important yet underresearched topics in radio history is programming. Potter (2022) argues that studying programming reveals how international broadcasting functioned as soft power and public diplomacy. Despite its relevance, radio historians have largely overlooked this topic, as the abundance and heterogeneity of source material (radio guides, logbooks) has proved a formidable hurdle. While some studies contain samples of limited intervals (MacLennan 2005), we lack systematic methods to reconstruct programming strategies over longer periods.

This paper presents a computational pipeline to reconstruct the historical playlists of the Indonesian programme of Radio Netherlands Wereldomroep (RNW), 1950–1966, and reports findings on music and genre trends transmitted to Indonesian audiences.

## Data

The RNW left an extensive set of broadcast logbooks (1950–1966), digitised by the KITLV in Leiden. The collection comprises cue sheets, daily reports (dagrapport), technical logs, news scripts, and music programme sheets, of which daily reports and music programme sheets structurally contain extractable music references with record identifiers that enable linking to commercial releases.

## Methods

The pipeline proceeds in four stages: (1) document parsing, converting PDF page images to structured Markdown using Infinity-Parser-7B (82.5 on olmOCR-Bench); (2) classification, identifying music-bearing pages via fuzzy regex detection of document-type headers; (3) metadata extraction, using Qwen2.5-VL 32B Instruct AWQ prompted with three few-shot examples per document type to extract label, catalog number, artists, and broadcast time per entry; (4) linking, matching extracted identifiers to the Discogs music database via a four-step rule-based fallback with label normalisation.

Overall match rate is 56.7% (40,244 of 71,016 records), rising from 48% in 1950 to ~70% for 1965–66. Indonesian repertoire matches at 21.6% versus 58.8% for non-Indonesian records, but this gap does not affect the Indonesian share analysis: records are classified as Indonesian prior to matching, using label names, catalog number patterns, and title-language detection. Discogs metadata underpins the genre and style analyses; inverse-probability weighting to correct for the fact that some record types match more often than others changes genre shares by less than 1 percentage point, indicating the matched subset is representative. Full evaluation results will be presented at the conference.

## Findings

Genre analysis reveals that Rock & Roll's rise was one of expansion rather than displacement (Figure 1). Its share among style-tagged records crossed Swing's between 1959 and 1960 (11.5% vs. 11.7% in 1959; 20.8% vs. 11.2% in 1960). Bayesian regression on daily report pages shows Rock & Roll's absolute count growing by roughly 32% per year (rate ratio 1.32, 94% credible interval [1.27, 1.37]) while Swing remained essentially flat (RR 1.02, 94% CI [0.97, 1.05]). By 1965, Rock & Roll reached 29% share and Swing had declined to 5%, not because Swing records disappeared but because the expanding playlist diluted their share.

This growth is entirely non-Indonesian: non-Indonesian records rise from 3,288 to 4,348 (+87/yr, p<0.001), while Indonesian records decline from 427 to 153 (−9/yr, p=0.01). Beneath the modestly growing total playlist (+78 records/yr, p=0.001), two opposing trends are visible: Western repertoire expanded while Indonesian repertoire contracted.

Indonesian repertoire declined from 11.5% (1950) to 3–4% (1965–66) across all document types, and from 12.7% to ~3% when restricted to the Indonesian-service broadcast only. Bayesian Beta regression confirms the decline across all extracted music records (−0.32%/yr, 94% CI [−0.49, −0.16]) and when restricted to daily reports (−0.45%/yr, 94% CI [−0.64, −0.29]), while the Indonesian-service subset is inconclusive (−0.17%/yr, 94% CI [−0.41, +0.07]) (Figure 2). Together these findings offer new empirical grounding for interpreting how RNW's Indonesian service navigated the cultural politics of post-colonial public diplomacy through its music programming. The enriched dataset will be made publicly available, enabling further research into RNW's programming history.

## Figure captions

**Figure 1.** Rock & Roll/Beat and Swing/Big Band on daily report pages, 1950–1966. Left: share of style-tagged matched records, showing the crossover between 1959 and 1960. Right: absolute record counts with Bayesian 94% credible bands. Rock & Roll grows at a rate ratio of 1.32/yr (94% CI [1.27, 1.37]), while Swing is essentially flat (RR 1.02/yr, 94% CI [0.97, 1.05]).

**Figure 2.** Indonesian repertoire share under three specifications, 1950–1966. Left: observed shares with Bayesian Beta regression 94% credible bands for all document types (red), daily reports only (blue), and Indonesian-service daily reports only (green). Right: posterior slope distributions showing the decline is robust across the first two specifications. Marginal effects: all records −0.32%/yr (94% CI [−0.49, −0.16]), daily reports −0.45%/yr (94% CI [−0.64, −0.29]), Indonesian-service −0.17%/yr (94% CI [−0.41, +0.07]).
