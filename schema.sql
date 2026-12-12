-- EduMotion Studio — MariaDB / MySQL 8 schema
CREATE DATABASE IF NOT EXISTS edumotion CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE edumotion;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    role ENUM('user', 'admin') NOT NULL DEFAULT 'user',
    plan_tier ENUM('free', 'creator', 'pro') NOT NULL DEFAULT 'free',
    credits_balance DECIMAL(10, 2) NOT NULL DEFAULT 0.00,
    email_verified TINYINT(1) NOT NULL DEFAULT 1,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    voice_id VARCHAR(40) NOT NULL DEFAULT 'th_female',
    podcast_token VARCHAR(64) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_users_email (email),
    UNIQUE KEY uq_users_podcast (podcast_token)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS user_api_keys (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    provider ENUM('gemini', 'claude', 'openai', 'veo', 'kling', 'runway', 'elevenlabs') NOT NULL,
    encrypted_key TEXT NOT NULL,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_keys_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    UNIQUE KEY uq_user_provider (user_id, provider)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS projects (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    title VARCHAR(255) NOT NULL,
    content_type ENUM('explainer', 'podcast', 'coaching', 'short_tip') NOT NULL,
    source_type ENUM('url', 'pdf', 'audio', 'topic_prompt', 'text') NOT NULL,
    source_content LONGTEXT,
    llm_provider VARCHAR(50) NOT NULL DEFAULT 'local',
    video_engine VARCHAR(50) NOT NULL DEFAULT 'hybrid_motion',
    aspect_ratio ENUM('16:9', '9:16', '1:1') NOT NULL DEFAULT '16:9',
    voice_id VARCHAR(40) NOT NULL DEFAULT 'th_female',
    subtitle_style ENUM('minimal', 'karaoke') NOT NULL DEFAULT 'minimal',
    status ENUM('draft', 'queued', 'processing', 'completed', 'failed') NOT NULL DEFAULT 'draft',
    progress_percent INT NOT NULL DEFAULT 0,
    current_step VARCHAR(120) NULL,
    output_video_url TEXT NULL,
    estimated_cost DECIMAL(10, 4) NOT NULL DEFAULT 0.0000,
    error_message TEXT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_projects_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS project_scenes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    project_id INT NOT NULL,
    scene_order INT NOT NULL,
    narration_text TEXT NOT NULL,
    on_screen_text VARCHAR(255) NULL,
    visual_prompt TEXT NULL,
    asset_url TEXT NULL,
    audio_url TEXT NULL,
    duration_sec DECIMAL(6, 2) NOT NULL DEFAULT 5.00,
    CONSTRAINT fk_scenes_project FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    UNIQUE KEY uq_scene_order (project_id, scene_order)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS publish_schedules (
    id INT AUTO_INCREMENT PRIMARY KEY,
    project_id INT NOT NULL,
    platform ENUM('youtube', 'tiktok', 'facebook', 'instagram', 'spotify_rss') NOT NULL,
    scheduled_time DATETIME NOT NULL,
    post_title VARCHAR(255) NULL,
    post_description TEXT NULL,
    publish_status ENUM('scheduled', 'published', 'failed') NOT NULL DEFAULT 'scheduled',
    platform_post_id VARCHAR(150) NULL,
    status_note VARCHAR(500) NULL,
    views_count INT NOT NULL DEFAULT 0,
    subscribers_gained INT NOT NULL DEFAULT 0,
    retention_rate DECIMAL(5, 2) NULL,
    last_synced_at TIMESTAMP NULL,
    CONSTRAINT fk_sched_project FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS provider_costs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    engine_id VARCHAR(50) NOT NULL,
    cost_per_sec_usd DECIMAL(8, 4) NOT NULL DEFAULT 0,
    flat_cost_usd DECIMAL(8, 4) NOT NULL DEFAULT 0,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_engine (engine_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS job_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    project_id INT NOT NULL,
    level VARCHAR(16) NOT NULL DEFAULT 'info',
    message VARCHAR(500) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_logs_project FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS password_resets (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    token_hash VARCHAR(128) NOT NULL,
    expires_at DATETIME NOT NULL,
    used_at DATETIME NULL,
    CONSTRAINT fk_reset_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
