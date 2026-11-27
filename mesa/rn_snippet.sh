# End of rn (and re) in the MESA work folder: after the run stops, rebuild the tables if
# run_star_extras asked for them; update-opacities restarts the run with ./re.
if [ -f "LOGS/opacity_trigger_active.flag" ]; then
    update-opacities --config adaptive_opacity.yaml
else
    echo "finished"
fi
