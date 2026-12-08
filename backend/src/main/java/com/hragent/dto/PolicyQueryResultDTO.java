package com.hragent.dto;

import java.util.List;
import java.util.Map;

public class PolicyQueryResultDTO {
    private String answer;
    private String source;
    private List<Map<String, Object>> sources;
    private String retrievalMode;

    public String getAnswer() { return answer; }
    public void setAnswer(String answer) { this.answer = answer; }
    public String getSource() { return source; }
    public void setSource(String source) { this.source = source; }
    public List<Map<String, Object>> getSources() { return sources; }
    public void setSources(List<Map<String, Object>> sources) { this.sources = sources; }
    public String getRetrievalMode() { return retrievalMode; }
    public void setRetrievalMode(String retrievalMode) { this.retrievalMode = retrievalMode; }
}
