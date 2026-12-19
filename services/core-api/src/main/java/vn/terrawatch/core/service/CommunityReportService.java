package vn.terrawatch.core.service;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import vn.terrawatch.core.repository.SpatialRepository;

import java.util.List;
import java.util.Map;

@Service
public class CommunityReportService {

    private final SpatialRepository spatialRepository;

    public CommunityReportService(SpatialRepository spatialRepository) {
        this.spatialRepository = spatialRepository;
    }

    public List<Map<String, Object>> listReports() {
        return spatialRepository.listCommunityReports();
    }

    public Map<String, Object> updateStatus(Integer reportId, String status) {
        int updated = spatialRepository.updateReportStatus(reportId, status);
        if (updated == 0) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Report not found with id: " + reportId);
        }
        return Map.of("reportId", reportId, "status", status);
    }
}
