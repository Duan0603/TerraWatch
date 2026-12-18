package vn.terrawatch.core.repository;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.jdbc.core.JdbcTemplate;
import vn.terrawatch.core.entity.MonitoringArea;

import java.util.List;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

/** Custom queries of {@link MonitoringAreaJpaRepository}. */
@DataJpaTest(showSql = false)
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
class MonitoringAreaJpaRepositoryDbTest {
    @Autowired MonitoringAreaJpaRepository areas;
    @Autowired JdbcTemplate jdbc;

    private int area(boolean active) {
        return jdbc.queryForObject("""
            INSERT INTO gis_schema.monitoring_areas (name, geom, is_active)
            VALUES (?, ST_GeomFromText('MULTIPOLYGON(((106 10, 106.01 10, 106.01 10.01, 106 10.01, 106 10)))', 4326), ?) RETURNING area_id
            """, Integer.class, "jpa-area-" + UUID.randomUUID(), active);
    }

    @Test
    void findByIsActiveTrueSkipsDeactivatedAreas() {
        int active = area(true);
        int inactive = area(false);

        List<Integer> ids = areas.findByIsActiveTrue().stream().map(MonitoringArea::getAreaId).toList();

        assertThat(ids).contains(active).doesNotContain(inactive);
        assertThat(areas.findByIsActiveTrue()).extracting(MonitoringArea::getIsActive).containsOnly(true);
    }
}
