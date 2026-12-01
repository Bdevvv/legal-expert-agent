use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CheckEvent {
    pub run_id: String,
    pub timestamp: String,
    pub trigger_mode: String,
    pub status: String,
    pub feeds_scanned: Vec<String>,
    pub total_feed_items: usize,
    pub new_notifications_found: usize,
    pub downloaded_count: usize,
    pub downloaded_pdfs: Vec<String>,
    pub duration_seconds: f64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FeedItem {
    pub title: String,
    pub url: String,
    pub source: String,
    pub jurisdiction: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct LedgerEntry {
    #[serde(default)]
    pub amendment_id: Option<String>,
    #[serde(default)]
    pub parent_act_id: Option<String>,
    #[serde(default)]
    pub parent_act_name: Option<String>,
    #[serde(default)]
    pub notification_type: Option<String>,
    #[serde(default)]
    pub notification_ref: Option<String>,
    #[serde(default)]
    pub issue_date: Option<String>,
    #[serde(default)]
    pub effective_date: Option<String>,
    #[serde(default)]
    pub sections_affected: Option<Vec<String>>,
    #[serde(default)]
    pub summary: Option<String>,
    #[serde(default)]
    pub local_pdf: Option<String>,
    #[serde(default)]
    pub official_url: Option<String>,
}

#[derive(Debug, Clone)]
pub struct FeedConfig {
    pub key: &'static str,
    pub name: &'static str,
    pub url: &'static str,
    pub host: &'static str,
    pub base_url: &'static str,
    pub jurisdiction: &'static str,
}
