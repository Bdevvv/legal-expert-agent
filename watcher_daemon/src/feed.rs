use crate::models::{FeedConfig, FeedItem};
use anyhow::Result;
use regex::Regex;
use reqwest::header::{HeaderMap, HeaderValue, HOST, USER_AGENT};
use std::time::Duration;

pub const FEEDS: &[FeedConfig] = &[
    FeedConfig {
        key: "kerala_government_orders",
        name: "Kerala Labour Commissionerate Government Orders",
        url: "https://117.193.73.135/en/government-orders",
        host: "lc.kerala.gov.in",
        base_url: "https://lc.kerala.gov.in",
        jurisdiction: "Kerala",
    },
    FeedConfig {
        key: "kerala_minimum_wages",
        name: "Kerala Minimum Wages Scheduled Employment Revisions",
        url: "https://117.193.73.135/en/minimum-wage-notifications",
        host: "lc.kerala.gov.in",
        base_url: "https://lc.kerala.gov.in",
        jurisdiction: "Kerala",
    },
];

pub async fn fetch_feed_items(cfg: &FeedConfig) -> Result<Vec<FeedItem>> {
    let mut headers = HeaderMap::new();
    headers.insert(HOST, HeaderValue::from_static(cfg.host));
    headers.insert(USER_AGENT, HeaderValue::from_static("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"));

    let client = reqwest::Client::builder()
        .danger_accept_invalid_certs(true)
        .danger_accept_invalid_hostnames(true)
        .timeout(Duration::from_secs(15))
        .default_headers(headers)
        .build()?;

    let response = match client.get(cfg.url).send().await {
        Ok(resp) => resp,
        Err(e) => {
            eprintln!("[WARN] Failed to fetch {}: {}", cfg.name, e);
            return Ok(Vec::new());
        }
    };

    let html = response.text().await?;
    let link_re = Regex::new(r#"<a[^>]+href=['"]([^'"]+\.pdf)['"][^>]*>(.*?)</a>"#)?;
    let tag_re = Regex::new(r"<[^>]+>")?;
    let space_re = Regex::new(r"\s+")?;

    let mut items = Vec::new();

    for caps in link_re.captures_iter(&html) {
        let link = caps.get(1).map_or("", |m| m.as_str());
        let raw_title = caps.get(2).map_or("", |m| m.as_str());

        let stripped = tag_re.replace_all(raw_title, "");
        let mut title = space_re.replace_all(&stripped, " ").trim().to_string();
        if title.is_empty() {
            title = std::path::Path::new(link)
                .file_stem()
                .and_then(|s| s.to_str())
                .unwrap_or("untitled")
                .to_string();
        }

        let full_url = if link.starts_with("http://") || link.starts_with("https://") {
            link.to_string()
        } else if link.starts_with('/') {
            format!("{}{}", cfg.base_url, link)
        } else {
            format!("{}/{}", cfg.base_url, link)
        };

        items.push(FeedItem {
            title,
            url: full_url,
            source: cfg.name.to_string(),
            jurisdiction: cfg.jurisdiction.to_string(),
        });
    }

    Ok(items)
}
