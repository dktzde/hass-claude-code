Entity integrations, system integrations, and additional integration pages are not part of the [list of integrations](/integrations/). To learn what they are, refer to [Entity and system integrations](/docs/configuration/entity-and-system-integrations/).

Search the following list to find the documentation of an entity integration, a system integration, or an additional integration page.

{%- assign entity_integrations = site.integrations | where: "ha_integration_type", "entity" | sort: "title" -%}
{%- assign additional_pages = site.integrations | where_exp: "item", "item.slug contains '.'" | sort: "title" -%}
{%- assign system_integrations = site.integrations | where: "ha_integration_type", "system" | sort: "title" -%}

  <form onsubmit="event.preventDefault(); return false">
    <input type="text" name="search" id="search" class="search text-input"
      aria-label="Search entity integrations, system integrations, and additional integration pages"
      placeholder="Search entity integrations, system integrations, and additional pages..." />
  </form>

  
    <h2 id="entity-integrations">Entity integrations</h2>
    
      {%- for integration in entity_integrations %}
      {%- assign page_text = integration.content | strip -%}
      {%- if page_text == "" %}{% continue %}{% endif %}
      
        {{ integration.title }}
        {{ integration.description }}
      
      {%- endfor %}
    
  
  
    <h2 id="system-integrations">System integrations</h2>
    
      {%- for integration in system_integrations %}
      {%- assign page_text = integration.content | strip -%}
      {%- if page_text == "" %}{% continue %}{% endif %}
      
        {{ integration.title }}
        {{ integration.description }}
      
      {%- endfor %}
    
  
  
    <h2 id="additional-integration-pages">Additional integration pages</h2>
    
      {%- for integration in additional_pages %}
      {%- assign page_text = integration.content | strip -%}
      {%- if page_text == "" %}{% continue %}{% endif %}
      
        {{ integration.title }}
        {{ integration.description }}
      
      {%- endfor %}
    
  
  
    No integrations match your search.
  

<script>
(function () {
  var searchEl = document.getElementById('search');
  var categories = document.querySelectorAll('.tf-category');
  var noResults = document.querySelector('.tf-no-results');

  function applyFilter() {
    var search = searchEl.value.toLowerCase().trim();
    var visibleCount = 0;

    categories.forEach(function (cat) {
      var catVisible = false;

      cat.querySelectorAll('.tf-item').forEach(function (row) {
        var title = row.getAttribute('data-title');
        var desc = row.getAttribute('data-desc');

        if (!search || title.indexOf(search) !== -1 || desc.indexOf(search) !== -1) {
          row.classList.remove('hidden');
          catVisible = true;
          visibleCount++;
        } else {
          row.classList.add('hidden');
        }
      });

      cat.classList.toggle('hidden', !catVisible);
    });

    noResults.style.display = visibleCount === 0 ? '' : 'none';
  }

  var debounceTimer;
  searchEl.addEventListener('input', function () {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(applyFilter, 200);
  });
})();
</script>
